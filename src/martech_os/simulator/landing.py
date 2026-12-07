"""Write source exports to the landing zone, deterministically.

Same seed -> byte-identical files: gzip headers carry no timestamp, records are written in a
stable order, and every file is listed with its sha256 in `_manifest.json`.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import orjson

from martech_os.simulator.params import SimConfig
from martech_os.simulator.sources import (
    DAY,
    DEVICES,
    GEOS,
    STREAM_ID,
    Event,
    Hit,
    iso,
)
from martech_os.simulator.traps import TrapPlan, corrupt_ads, corrupt_event, corrupt_ga4

ADS_COLUMNS = ("date", "platform", "campaign_id", "campaign_name", "spend", "impressions", "clicks")
ADS_COLUMNS += ("currency",)


def _param(key: str, value: object) -> dict:
    slot = "int_value" if isinstance(value, int) else "string_value"
    return {"key": key, "value": {slot: value}}


def render_hit(hit: Hit, event_date: str) -> dict:
    params = [_param("page_location", hit.page)]
    if hit.name == "page_view":
        if hit.title:
            params.append(_param("page_title", hit.title))
        if hit.referrer:
            params.append(_param("page_referrer", hit.referrer))
        params.append(_param("engagement_time_msec", hit.engagement))
    if hit.name == "generate_lead":
        params.insert(0, _param("form_id", hit.form_id))
    params += [_param("ga_session_id", hit.sid), _param("ga_session_number", hit.snum)]
    granted = "Yes" if hit.consent else "No"
    name, medium, source = hit.first_touch
    return {
        "event_date": event_date,
        "event_timestamp": int(round(hit.ts * 1_000_000)),
        "event_name": hit.name,
        "event_params": params,
        "user_id": None,
        # Consent Mode: without analytics consent GA4 sends cookieless pings (no client id).
        "user_pseudo_id": hit.cookie if hit.consent else None,
        "privacy_info": {
            "analytics_storage": granted,
            "ads_storage": granted,
            "uses_transient_token": "No" if hit.consent else "Yes",
        },
        "device": DEVICES[hit.device],
        "geo": GEOS[hit.geo],
        "traffic_source": {"name": name, "medium": medium, "source": source},
        "collected_traffic_source": hit.tag.collected() if hit.tag else None,
        "stream_id": STREAM_ID,
        "platform": "WEB",
    }


def render_event(event: Event, schema_ref: str) -> dict:
    return {
        "event_id": event.event_id,
        "event": event.event,
        "event_time": iso(event.ts),
        "received_at": iso(event.received + event.lag),
        "source": event.source,
        "schema": schema_ref,
        "properties": event.props,
    }


class Landing:
    """Writes source exports under `root`. A `tag` names a later delivery (the response phase):
    `crm/<tag>_YYYY-MM.jsonl.gz`, `ga4/events_YYYYMMDD_<tag>.jsonl.gz`, `_<tag>_manifest.json` —
    next to, never over, the files phase 1 wrote."""

    def __init__(self, root: Path, cfg: SimConfig, tag: str | None = None) -> None:
        self.root, self.cfg, self.tag = root, cfg, tag
        self.files: dict[str, dict[str, object]] = {}
        self.offset = cfg.utc_offset_hours * 3600.0
        self._dates: dict[int, str] = {}

    def _record(self, path: Path, rows: int) -> None:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.files[str(path.relative_to(self.root))] = {"rows": rows, "sha256": digest}

    def _write_gz(self, rel: str, lines: Iterable[bytes]) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = 0
        with (
            path.open("wb") as raw,
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=1, mtime=0) as gz,
        ):
            for line in lines:
                gz.write(line + b"\n")
                rows += 1
        self._record(path, rows)

    def local_date(self, ts: float) -> tuple[int, str]:
        day = int((ts + self.offset) // DAY)
        if day not in self._dates:
            self._dates[day] = datetime.fromtimestamp(day * DAY, UTC).strftime("%Y%m%d")
        return day, self._dates[day]

    def ga4(self, hits: list[Hit], plan: TrapPlan) -> None:
        """One file per export day; a late row lands in a later day's export."""
        keyed = []
        for idx, hit in enumerate(hits):
            day, _ = self.local_date(hit.ts)
            keyed.append((day + plan.late_days.get(idx, 0), hit.ts, idx))
        keyed.sort()

        def lines_for(group: list[tuple[int, float, int]]) -> Iterator[bytes]:
            for _, _, idx in group:
                hit = hits[idx]
                row = render_hit(hit, self.local_date(hit.ts)[1])
                reason = plan.malformed.get(idx)
                yield corrupt_ga4(row, reason) if reason else orjson.dumps(row)

        start = 0
        while start < len(keyed):
            export_day = keyed[start][0]
            end = start
            while end < len(keyed) and keyed[end][0] == export_day:
                end += 1
            stamp = datetime.fromtimestamp(export_day * DAY, UTC).strftime("%Y%m%d")
            suffix = f"_{self.tag}" if self.tag else ""
            self._write_gz(f"ga4/events_{stamp}{suffix}.jsonl.gz", lines_for(keyed[start:end]))
            start = end

    def events(self, source: str, events: list[Event], plan: TrapPlan, schema_refs: dict) -> None:
        """Webhook streams, partitioned by the month they were received (UTC)."""
        for idx, day_count in plan.late_days.items():
            events[idx].lag = day_count * DAY
        order = sorted(range(len(events)), key=lambda i: (events[i].received + events[i].lag, i))
        by_month: dict[str, list[int]] = {}
        for idx in order:
            ev = events[idx]
            moment = datetime.fromtimestamp(ev.received + ev.lag, UTC)
            by_month.setdefault(moment.strftime("%Y-%m"), []).append(idx)

        def lines_for(indices: list[int]) -> Iterator[bytes]:
            for idx in indices:
                ev = events[idx]
                row = render_event(ev, schema_refs[ev.event])
                reason = plan.malformed.get(idx)
                line = corrupt_event(row, reason) if reason else orjson.dumps(row)
                yield line
                if idx in plan.duplicates:
                    yield line  # at-least-once delivery: the same webhook, twice

        for month, indices in sorted(by_month.items()):
            prefix = self.tag or "received"
            self._write_gz(f"{source}/{prefix}_{month}.jsonl.gz", lines_for(indices))

    def ads(self, rows: list[dict], plan: TrapPlan) -> None:
        """Daily campaign exports, one CSV per platform and month."""
        groups: dict[str, list[dict]] = {}
        for idx, row in enumerate(rows):
            reason = plan.malformed.get(idx)
            out = corrupt_ads(row, reason) if reason else row
            groups.setdefault(f"ads/{row['platform']}_{row['date'][:7]}.csv", []).append(out)
        for rel, group in sorted(groups.items()):
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=ADS_COLUMNS, lineterminator="\n")
            writer.writeheader()
            for row in sorted(group, key=lambda r: (r["date"], r["campaign_name"])):
                writer.writerow(row)
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(buffer.getvalue(), encoding="utf-8")
            self._record(path, len(group))

    def write_manifest(self, extra: dict[str, object]) -> Path:
        manifest = {**extra, "files": dict(sorted(self.files.items()))}
        path = self.root / (f"_{self.tag}_manifest.json" if self.tag else "_manifest.json")
        path.write_bytes(orjson.dumps(manifest, option=orjson.OPT_INDENT_2) + b"\n")
        return path
