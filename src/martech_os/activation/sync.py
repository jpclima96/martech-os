"""Reverse ETL: the warehouse's decisions, written into the CRM and the email tool under rules.

The destinations (`data/destinations.duckdb`, schemas `crm` and `esp`) stand in for systems outside
the warehouse that other teams own. The rules in `rules.yaml` decide what the stack may touch:

- **allowlist** — only the `writable` fields; anything else raises `WriteBackViolation` before a
  single value is sent;
- **diff, then write** — only values that differ are written, so a second run changes nothing;
- **logged batches** — every change is recorded (field, before, after) in
  `activation.sync_log`, every run in `activation.sync_batches`, together with a fingerprint of the
  protected (sales-owned) fields before and after: proof they were not touched;
- **rollback** — `rollback(batch_id)` writes every `before` back and logs that as a batch too;
- **consent gate** — before adding anyone to the nurture list, marketing consent is checked again
  against the customer record at send time; a lead that fails it is blocked and logged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

from martech_os.activation.assign import rules

SALES_OWNERS = ("ana.souza", "bruno.lima", "carla.mendes", "diego.rocha")
ARM_VALUES = {"treatment": "ai_nurture", "holdout": "holdout", "not_eligible": "standard"}


class WriteBackViolation(RuntimeError):
    """The stack tried to write a field it does not own."""


@dataclass
class BatchReport:
    batch_id: str
    destination: str
    records_changed: int = 0
    fields_changed: int = 0
    blocked_by_consent: int = 0
    protected_unchanged: bool = True
    dry_run: bool = False
    changes: list[dict[str, object]] = field(default_factory=list)


def check_writable(destination: str, fields: list[str]) -> None:
    spec = rules()["destinations"][destination]
    allowed = set(spec.get("writable", []))
    illegal = sorted(set(fields) - allowed)
    if illegal:
        raise WriteBackViolation(
            f"{destination}: {', '.join(illegal)} not writable by the stack "
            f"(owner: {spec['owner']}; allowed: {', '.join(sorted(allowed)) or 'none'})"
        )


# -- destination state ----------------------------------------------------------------------------


def _init_destinations(dest: duckdb.DuckDBPyConnection, wh: duckdb.DuckDBPyConnection) -> None:
    """First contact with the tools: the CRM already holds every lead, with sales-owned fields."""
    dest.execute("create schema if not exists crm")
    dest.execute("create schema if not exists esp")
    exists = dest.execute(
        "select count(*) from information_schema.tables "
        "where table_schema = 'crm' and table_name = 'leads'"
    ).fetchall()[0][0]
    if not exists:
        contacts = wh.execute("""
            select primary_lead_id as lead_id, email, company_name, first_form_id
            from marts.dim_contacts order by primary_lead_id""").df()
        contacts["owner"] = [SALES_OWNERS[hash_index(lead)] for lead in contacts["lead_id"]]
        contacts["lifecycle_stage"] = (
            contacts["first_form_id"]
            .map({"demo_request": "sales_accepted", "free_trial": "trial"})
            .fillna("marketing_lead")
        )
        dest.register("contacts", contacts)
        dest.execute("""
            create table crm.leads as select
                lead_id, email, company_name, owner, lifecycle_stage,
                cast(null as varchar) as sales_notes,
                cast(null as double) as ai_lead_score,
                cast(null as integer) as ai_score_decile,
                cast(null as varchar) as ai_score_reasons,
                cast(null as timestamptz) as ai_scored_at,
                cast(null as varchar) as ai_nurture_arm,
                cast(null as varchar) as ai_model_version
            from contacts""")
        dest.unregister("contacts")
    dest.execute("""
        create table if not exists esp.list_members (
            list_name varchar, lead_id varchar, email varchar, added_at timestamptz,
            batch_id varchar
        )""")


def hash_index(lead_id: str) -> int:
    return sum(lead_id.encode()) % len(SALES_OWNERS)


def _protected_fingerprint(dest: duckdb.DuckDBPyConnection) -> str:
    columns = rules()["destinations"]["crm"]["protected"]
    concat = " || '|' || ".join(f"coalesce(cast({c} as varchar), '∅')" for c in columns)
    return dest.execute(
        f"select md5(string_agg(lead_id || '|' || {concat}, '\n' order by lead_id)) from crm.leads"
    ).fetchall()[0][0]


# -- warehouse-side log ---------------------------------------------------------------------------


def _ensure_log(wh: duckdb.DuckDBPyConnection) -> None:
    wh.execute("create schema if not exists activation")
    wh.execute("""
        create table if not exists activation.sync_batches (
            batch_id varchar, destination varchar, synced_at timestamptz, kind varchar,
            records_changed bigint, fields_changed bigint, blocked_by_consent bigint,
            protected_before varchar, protected_after varchar, rolls_back varchar,
            rolled_back_by varchar
        )""")
    wh.execute("""
        create table if not exists activation.sync_log (
            batch_id varchar, destination varchar, record_key varchar, field varchar,
            before_value varchar, after_value varchar, detail varchar
        )""")


def _next_batch_id(wh: duckdb.DuckDBPyConnection, destination: str) -> str:
    n = wh.execute("select count(*) from activation.sync_batches").fetchall()[0][0]
    return f"B{n + 1:04d}-{destination}"


def _as_text(value: object) -> str | None:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    if isinstance(value, float):
        return repr(round(value, 6))
    if isinstance(value, pd.Timestamp | datetime):
        return pd.Timestamp(value).tz_convert("UTC").isoformat()
    return str(value)


# -- desired state -----------------------------------------------------------------------------


def desired_crm(wh: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    frame = wh.execute("""
        select
            a.lead_id,
            round(a.score, 6) as ai_lead_score,
            cast(a.decile as integer) as ai_score_decile,
            concat_ws('; ', s.reason_1, s.reason_2, s.reason_3) as ai_score_reasons,
            a.assigned_at as ai_scored_at,
            a.arm as ai_nurture_arm,
            a.model_version as ai_model_version
        from activation.assignments as a
        join ml.lead_scores as s on s.lead_id = a.lead_id
        order by a.lead_id""").df()
    frame["ai_nurture_arm"] = frame["ai_nurture_arm"].map(ARM_VALUES)
    return frame


def desired_esp(wh: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(members to have on the list, treatment leads blocked by the consent gate)."""
    frame = wh.execute("""
        select
            a.lead_id, c.email,
            coalesce(c.consent_marketing, false) and c.unsubscribed_at is null as passes_gate
        from activation.assignments as a
        join marts.dim_contacts as c on c.primary_lead_id = a.lead_id
        where a.arm = 'treatment'
        order by a.lead_id""").df()
    return frame[frame["passes_gate"]], frame[~frame["passes_gate"]]


# -- sync ----------------------------------------------------------------------------------------


def _sync_crm(wh, dest, dry_run: bool) -> BatchReport:  # noqa: ANN001
    desired = desired_crm(wh)
    fields = [c for c in desired.columns if c != "lead_id"]
    check_writable("crm", fields)
    current = dest.execute(f"select lead_id, {', '.join(fields)} from crm.leads").df()
    merged = desired.merge(current, on="lead_id", how="inner", suffixes=("", "__now"))
    report = BatchReport(_next_batch_id(wh, "crm"), "crm", dry_run=dry_run)
    changed_records = set()
    for name in fields:
        after = merged[name].map(_as_text)
        before = merged[f"{name}__now"].map(_as_text)
        diff = merged[after.ne(before) & ~(after.isna() & before.isna())]
        if diff.empty:
            continue
        for lead_id, b, a in zip(
            diff["lead_id"], before[diff.index], after[diff.index], strict=True
        ):
            report.changes.append({"record_key": lead_id, "field": name, "before_value": b,
                                   "after_value": a, "detail": None})  # fmt: skip
            changed_records.add(lead_id)
        if not dry_run:
            dest.register("updates", diff[["lead_id", name]])
            dest.execute(
                f"update crm.leads set {name} = u.{name} from updates as u "
                "where crm.leads.lead_id = u.lead_id"
            )
            dest.unregister("updates")
    report.records_changed, report.fields_changed = len(changed_records), len(report.changes)
    return report


def _sync_esp(wh, dest, dry_run: bool) -> BatchReport:  # noqa: ANN001
    spec = rules()["destinations"]["esp"]
    members, blocked = desired_esp(wh)
    current = dest.execute(
        "select lead_id, email from esp.list_members where list_name = ?", [spec["list"]]
    ).df()
    to_add = members[~members["lead_id"].isin(current["lead_id"])]
    to_remove = current[~current["lead_id"].isin(members["lead_id"])]
    report = BatchReport(_next_batch_id(wh, "esp"), "esp", dry_run=dry_run)
    report.blocked_by_consent = len(blocked)
    list_field = f"list:{spec['list']}"
    for frame, before, after in ((to_add, "absent", "member"), (to_remove, "member", "absent")):
        for lead_id, email in zip(frame["lead_id"], frame["email"], strict=True):
            report.changes.append(
                {"record_key": lead_id, "field": list_field, "before_value": before,
                 "after_value": after, "detail": email}
            )  # fmt: skip
    for lead_id in blocked["lead_id"]:
        report.changes.append({"record_key": lead_id, "field": "consent_gate",
                               "before_value": None, "after_value": "blocked",
                               "detail": "no marketing consent at send time"})  # fmt: skip
    if not dry_run:
        now = datetime.now(UTC)
        adds = to_add.assign(list_name=spec["list"], added_at=now, batch_id=report.batch_id)
        dest.register("adds", adds[["list_name", "lead_id", "email", "added_at", "batch_id"]])
        dest.execute("insert into esp.list_members select * from adds")
        dest.unregister("adds")
        if not to_remove.empty:
            dest.register("removes", to_remove[["lead_id"]])
            dest.execute(
                "delete from esp.list_members where list_name = ? "
                "and lead_id in (select lead_id from removes)",
                [spec["list"]],
            )
            dest.unregister("removes")
    report.records_changed = len(to_add) + len(to_remove)
    report.fields_changed = report.records_changed
    return report


def _log(wh, report: BatchReport, before: str, after: str, kind: str,  # noqa: ANN001
         rolls_back: str | None = None) -> None:  # fmt: skip
    wh.execute(
        "insert into activation.sync_batches values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, null)",
        [report.batch_id, report.destination, datetime.now(UTC), kind, report.records_changed,
         report.fields_changed, report.blocked_by_consent, before, after, rolls_back],
    )  # fmt: skip
    if report.changes:
        log = pd.DataFrame(report.changes).assign(
            batch_id=report.batch_id, destination=report.destination
        )
        wh.register("log", log[["batch_id", "destination", "record_key", "field", "before_value",
                                "after_value", "detail"]])  # fmt: skip
        wh.execute("insert into activation.sync_log select * from log")
        wh.unregister("log")


def sync(wh: duckdb.DuckDBPyConnection, destinations: Path,
         dry_run: bool = False) -> list[BatchReport]:  # fmt: skip
    _ensure_log(wh)
    with duckdb.connect(str(destinations)) as dest:
        _init_destinations(dest, wh)
        reports = []
        for runner in (_sync_crm, _sync_esp):
            before = _protected_fingerprint(dest)
            report = runner(wh, dest, dry_run)
            after = _protected_fingerprint(dest)
            report.protected_unchanged = before == after
            if not report.protected_unchanged:
                raise WriteBackViolation(f"{report.batch_id}: sales-owned CRM fields changed")
            if not dry_run:
                _log(wh, report, before, after, "sync")
            reports.append(report)
    return reports


def rollback(wh: duckdb.DuckDBPyConnection, destinations: Path, batch_id: str) -> BatchReport:
    """Write back every `before` value of a batch; logged as a new batch."""
    _ensure_log(wh)
    batch = wh.execute(
        "select destination, rolled_back_by from activation.sync_batches where batch_id = ?",
        [batch_id],
    ).fetchall()
    if not batch:
        raise ValueError(f"unknown batch {batch_id}")
    destination, already = batch[0]
    if already:
        raise ValueError(f"{batch_id} was already rolled back by {already}")
    log = wh.execute(
        "select record_key, field, before_value, after_value, detail from activation.sync_log "
        "where batch_id = ? and field != 'consent_gate'",
        [batch_id],
    ).df()
    report = BatchReport(_next_batch_id(wh, destination), destination)
    with duckdb.connect(str(destinations)) as dest:
        before = _protected_fingerprint(dest)
        if destination == "crm":
            check_writable("crm", sorted(log["field"].unique()))
            types = dict(dest.execute(
                "select column_name, data_type from information_schema.columns "
                "where table_schema = 'crm' and table_name = 'leads'"
            ).fetchall())  # fmt: skip
            for name, rows in log.groupby("field"):
                dest.register("restore", rows[["record_key", "before_value"]])
                dest.execute(
                    f"update crm.leads set {name} = cast(r.before_value as {types[name]}) "
                    "from restore as r where crm.leads.lead_id = r.record_key"
                )
                dest.unregister("restore")
        else:
            list_name = rules()["destinations"]["esp"]["list"]
            added = log[log["after_value"] == "member"]
            removed = log[log["after_value"] == "absent"]
            if not added.empty:
                dest.register("undo", added[["record_key"]])
                dest.execute(
                    "delete from esp.list_members where list_name = ? "
                    "and lead_id in (select record_key from undo)",
                    [list_name],
                )
                dest.unregister("undo")
            now = datetime.now(UTC)
            for row in removed.itertuples():
                dest.execute(
                    "insert into esp.list_members values (?, ?, ?, ?, ?)",
                    [list_name, row.record_key, row.detail, now, report.batch_id],
                )
        after = _protected_fingerprint(dest)
    report.changes = [
        {"record_key": r.record_key, "field": r.field, "before_value": r.after_value,
         "after_value": r.before_value, "detail": r.detail}
        for r in log.itertuples()
    ]  # fmt: skip
    report.records_changed = log["record_key"].nunique()
    report.fields_changed = len(log)
    _log(wh, report, before, after, "rollback", rolls_back=batch_id)
    wh.execute(
        "update activation.sync_batches set rolled_back_by = ? where batch_id = ?",
        [report.batch_id, batch_id],
    )
    return report
