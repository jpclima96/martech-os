"""Load the landing zone into the warehouse's `raw` schema: validated, quarantined, audited.

Raw stays raw. Valid records are loaded exactly as they arrived — GA4 keeps its nested
`event_params` STRUCT[] so L2 can `UNNEST` it as in BigQuery, contract events keep `properties` as
JSON — plus lineage columns. Nothing is normalised here; that is staging's job (L2).

Every run is a full refresh, so loading twice gives the same tables. JSON files are validated in
parallel worker processes (one file per task); results are merged in file order, so the output does
not depend on the number of workers.
"""

from __future__ import annotations

import csv
import gzip
import json
import multiprocessing
import os
import shutil
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from martech_os.collection.plan import TrackingPlan
from martech_os.collection.validate import ContractValidator, Rejection

PARAM_TYPE = (
    "STRUCT(key VARCHAR, value STRUCT("
    "string_value VARCHAR, int_value BIGINT, float_value DOUBLE, double_value DOUBLE))[]"
)
GA4_COLUMNS = {
    "event_date": "VARCHAR",
    "event_timestamp": "BIGINT",
    "event_name": "VARCHAR",
    "event_params": PARAM_TYPE,
    "user_id": "VARCHAR",
    "user_pseudo_id": "VARCHAR",
    "privacy_info": "STRUCT(analytics_storage VARCHAR, ads_storage VARCHAR, "
    "uses_transient_token VARCHAR)",
    "device": (
        "STRUCT(category VARCHAR, operating_system VARCHAR, web_info STRUCT(browser VARCHAR))"
    ),
    "geo": "STRUCT(country VARCHAR, region VARCHAR, city VARCHAR)",
    "traffic_source": "STRUCT(name VARCHAR, medium VARCHAR, source VARCHAR)",
    "collected_traffic_source": "STRUCT(manual_campaign_name VARCHAR, manual_source VARCHAR, "
    "manual_medium VARCHAR, manual_content VARCHAR, manual_term VARCHAR)",
    "stream_id": "VARCHAR",
    "platform": "VARCHAR",
}
EVENT_COLUMNS = {
    "event_id": "VARCHAR",
    "event": "VARCHAR",
    "event_time": "TIMESTAMPTZ",
    "received_at": "TIMESTAMPTZ",
    "source": "VARCHAR",
    "schema": "VARCHAR",
    "properties": "JSON",
}
ADS_TYPES = {
    "date": "DATE",
    "platform": "VARCHAR",
    "campaign_id": "VARCHAR",
    "campaign_name": "VARCHAR",
    "spend": "DECIMAL(12, 2)",
    "impressions": "BIGINT",
    "clicks": "BIGINT",
    "currency": "VARCHAR",
}
UTM_FIELDS = {"ga4": ("manual_source", "manual_medium"), "crm": ("utm_source", "utm_medium")}
VOCAB_FIELD = {"manual_source": "utm_source", "manual_medium": "utm_medium"}
PAYLOAD_LIMIT = 4_000


@dataclass
class LoadReport:
    received: Counter = field(default_factory=Counter)  # source -> records received
    loaded: Counter = field(default_factory=Counter)
    quarantined: Counter = field(default_factory=Counter)  # (source, reason) -> records
    utm: Counter = field(default_factory=Counter)  # (system, field, raw value, status, canonical)

    @property
    def total_quarantined(self) -> int:
        return sum(self.quarantined.values())

    def quarantined_by_reason(self) -> Counter:
        totals: Counter[str] = Counter()
        for (_, reason), n in self.quarantined.items():
            totals[reason] += n
        return totals

    def utm_outside_vocabulary(self) -> int:
        return sum(
            n
            for (_, _, _, status, _), n in self.utm.items()
            if status in {"known_variant", "unknown"}
        )


@dataclass
class FileScan:
    """What validating one landing file produced (picklable, so workers can return it)."""

    target: Path
    report: LoadReport
    quarantine: list[dict[str, object]]


def classify_utm(value: str | None, lookup: dict[str, str]) -> tuple[str, str | None]:
    """canonical | known_variant (mappable) | unknown (needs a decision) | missing."""
    if value is None or value == "":
        return "missing", None
    canonical_values = set(lookup.values())
    if value in canonical_values:
        return "canonical", value
    mapped = lookup.get(value.strip().lower())
    return ("known_variant", mapped) if mapped else ("unknown", None)


class Loader:
    def __init__(self, plan: TrackingPlan, validator: ContractValidator,
                 vocabulary: dict[str, dict[str, str]]) -> None:  # fmt: skip
        self.plan, self.validator, self.vocabulary = plan, validator, vocabulary
        self.report = LoadReport()
        self.quarantine: list[dict[str, object]] = []

    def _reject(self, source: str, rel: str, line_no: int, payload: str, rej: Rejection) -> None:
        self.quarantine.append(
            {
                "source": source,
                "source_file": rel,
                "line_number": line_no,
                "reason": rej.reason,
                "error_path": rej.path,
                "error_message": rej.message,
                "payload": payload[:PAYLOAD_LIMIT],
            }
        )
        self.report.quarantined[(source, rej.reason)] += 1

    def _audit_utm(self, system: str, values: dict) -> None:
        for name in UTM_FIELDS[system]:
            vocab = self.vocabulary[VOCAB_FIELD.get(name, name)]
            raw = values.get(name)
            status, canonical = classify_utm(raw, vocab)
            self.report.utm[(system, VOCAB_FIELD.get(name, name), raw, status, canonical)] += 1

    def scan_file(self, source: str, path: Path, landing: Path, tmp: Path) -> FileScan:
        """Validate every line; write valid lines (unchanged bytes) to a tmp file for DuckDB."""
        rel = str(path.relative_to(landing))
        target = tmp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "rb") as src, gzip.open(target, "wb", compresslevel=1) as dst:
            for line_no, line in enumerate(src, start=1):
                line = line.rstrip(b"\n")
                self.report.received[source] += 1
                record, rejection = self.validator.parse_line(source, line)
                if rejection is not None:
                    self._reject(source, rel, line_no, line.decode("utf-8", "replace"), rejection)
                    continue
                dst.write(line + b"\n")
                self.report.loaded[source] += 1
                if source == "ga4" and record.get("collected_traffic_source"):
                    self._audit_utm("ga4", record["collected_traffic_source"])
                elif source == "crm" and record["event"] == "lead_created":
                    self._audit_utm("crm", record["properties"])
        return FileScan(target, self.report, self.quarantine)

    def merge(self, scan: FileScan) -> Path:
        for mine, theirs in (
            (self.report.received, scan.report.received),
            (self.report.loaded, scan.report.loaded),
            (self.report.quarantined, scan.report.quarantined),
            (self.report.utm, scan.report.utm),
        ):
            mine.update(theirs)
        self.quarantine.extend(scan.quarantine)
        return scan.target

    def json_source(self, source: str, files: list[Path], landing: Path, tmp: Path,
                    pool: ProcessPoolExecutor | None) -> list[Path]:  # fmt: skip
        tasks = [(source, path, landing, tmp) for path in files]
        scans = pool.map(_scan_in_worker, tasks, chunksize=4) if pool else (
            Loader(self.plan, self.validator, self.vocabulary).scan_file(*task) for task in tasks
        )  # fmt: skip
        return [self.merge(scan) for scan in scans]  # map() keeps file order

    def csv_source(self, source: str, files: list[Path], landing: Path) -> pd.DataFrame:
        rows = []
        for path in files:
            rel = str(path.relative_to(landing))
            with path.open(encoding="utf-8", newline="") as handle:
                for line_no, row in enumerate(csv.DictReader(handle), start=2):  # 1 = header
                    self.report.received[source] += 1
                    typed, rejection = self.validator.check_csv_row(row)
                    if rejection is not None:
                        payload = ",".join(str(v) for v in row.values())
                        self._reject(source, rel, line_no, payload, rejection)
                        continue
                    rows.append({**typed, "_source_file": rel})
                    self.report.loaded[source] += 1
        return pd.DataFrame(rows, columns=[*ADS_TYPES, "_source_file"])


_worker: Loader | None = None


def _init_worker(plan: TrackingPlan, vocabulary: dict[str, dict[str, str]]) -> None:
    global _worker  # compiled validators can't be pickled, so each worker builds its own
    _worker = Loader(plan, ContractValidator(plan), vocabulary)


def _scan_in_worker(task: tuple[str, Path, Path, Path]) -> FileScan:
    assert _worker is not None
    _worker.report, _worker.quarantine = LoadReport(), []
    return _worker.scan_file(*task)


def worker_count() -> int:
    """`MOS_WORKERS` or one per CPU; 1 runs in-process (simplest to debug)."""
    return max(1, int(os.environ.get("MOS_WORKERS") or os.cpu_count() or 1))


def _columns_sql(columns: dict[str, str]) -> str:
    return "{" + ", ".join(f"'{name}': '{kind}'" for name, kind in columns.items()) + "}"


def _create_from_json(con: duckdb.DuckDBPyConnection, table: str, files: list[Path],
                      columns: dict[str, str], lineage_sql: str) -> None:  # fmt: skip
    file_list = "[" + ", ".join(f"'{p}'" for p in files) + "]"
    con.execute(
        f"create or replace table {table} as "
        f"select * exclude (filename), {lineage_sql}, current_timestamp as _loaded_at "
        f"from read_json({file_list}, format = 'newline_delimited', filename = true, "
        f"columns = {_columns_sql(columns)})"
    )


def load_landing(plan: TrackingPlan, validator: ContractValidator,
                 vocabulary: dict[str, dict[str, str]], landing: Path,
                 warehouse: Path) -> LoadReport:  # fmt: skip
    loader = Loader(plan, validator, vocabulary)
    tmp = warehouse.parent / "_collect_tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    json_files: dict[str, list[Path]] = {}
    ads_frame = pd.DataFrame()
    workers = worker_count()
    pool = (
        ProcessPoolExecutor(
            workers,
            mp_context=multiprocessing.get_context("spawn"),  # no fork after DuckDB threads
            initializer=_init_worker,
            initargs=(plan, vocabulary),
        )
        if workers > 1
        else None
    )
    try:
        for name, source in plan.sources.items():
            pattern = "*.jsonl.gz" if source.format != "csv" else "*.csv"
            files = sorted((landing / name).glob(pattern))
            if source.format == "csv":
                ads_frame = loader.csv_source(name, files, landing)
            else:
                json_files[name] = loader.json_source(name, files, landing, tmp, pool)
    finally:
        if pool is not None:
            pool.shutdown()

    warehouse.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(warehouse)) as con:
        con.execute("create schema if not exists raw")
        file_name = "regexp_extract(filename, '[^/]+$')"
        for name, files in json_files.items():
            lineage = f"'{name}/' || {file_name} as _source_file"
            if name == "ga4":
                lineage += (
                    f", strptime(regexp_extract({file_name}, 'events_([0-9]{{8}})', 1), "
                    "'%Y%m%d')::date as _export_date"
                )
            columns = GA4_COLUMNS if name == "ga4" else EVENT_COLUMNS
            table = "raw.ga4_events" if name == "ga4" else f"raw.{name}_events"
            _create_from_json(con, table, files, columns, lineage)

        con.register("ads_frame", ads_frame)
        casts = ", ".join(f"cast({col} as {kind}) as {col}" for col, kind in ADS_TYPES.items())
        con.execute(
            f"create or replace table raw.ads_daily_spend as select {casts}, _source_file, "
            "current_timestamp as _loaded_at from ads_frame"
        )
        con.unregister("ads_frame")

        quarantine = pd.DataFrame(
            loader.quarantine,
            columns=[
                "source",
                "source_file",
                "line_number",
                "reason",
                "error_path",
                "error_message",
                "payload",
            ],  # fmt: skip
        )
        con.register("quarantine_frame", quarantine)
        con.execute(
            "create or replace table raw.quarantine as select *, current_timestamp as _loaded_at "
            "from quarantine_frame"
        )
        con.unregister("quarantine_frame")

        report = loader.report
        audit = pd.DataFrame(
            [
                {
                    "source": s,
                    "received": report.received[s],
                    "loaded": report.loaded[s],
                    "quarantined": sum(n for (src, _), n in report.quarantined.items() if src == s),
                }
                for s in plan.sources
            ]  # fmt: skip
        )
        con.register("audit_frame", audit)
        con.execute(
            "create or replace table raw._load_audit as select *, current_timestamp as _loaded_at "
            "from audit_frame"
        )
        con.unregister("audit_frame")

        utm = pd.DataFrame(
            [
                {"system": sys_, "field": fld, "raw_value": raw, "status": status,
                 "canonical_value": canon, "records": n}
                for (sys_, fld, raw, status, canon), n in sorted(
                    report.utm.items(), key=lambda item: tuple(str(x) for x in item[0])
                )
            ],
            columns=["system", "field", "raw_value", "status", "canonical_value", "records"],
        )  # fmt: skip
        con.register("utm_frame", utm)
        con.execute("create or replace table raw._utm_audit as select * from utm_frame")
        con.unregister("utm_frame")

        # Which deliveries the landing zone holds: the decision-time export, and — once the world
        # has responded — the later delivery with what happened after each decision.
        manifests = pd.DataFrame(
            [
                {"manifest_file": path.name,
                 "phase": manifest.get("phase", "decision"),
                 "files": len(manifest.get("files", {})),
                 "records": sum(int(f["rows"]) for f in manifest.get("files", {}).values())}
                for path in sorted(landing.glob("_*manifest.json"))
                for manifest in [json.loads(path.read_text(encoding="utf-8"))]
            ],
            columns=["manifest_file", "phase", "files", "records"],
        )  # fmt: skip
        con.register("manifest_frame", manifests)
        con.execute(
            "create or replace table raw._landing_manifests as "
            "select *, current_timestamp as _loaded_at from manifest_frame"
        )
        con.unregister("manifest_frame")
    shutil.rmtree(tmp, ignore_errors=True)
    return report
