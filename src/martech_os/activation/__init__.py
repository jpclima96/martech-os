"""L4 — Activation. Randomise, then write the decisions into the CRM and the email tool under rules.

See README.md in this folder, docs/activation.md and ADR 0009. Reads `marts.fct_leads` and
`ml.lead_scores`; writes `activation.assignments` and the sync log in the warehouse, and the
dedicated fields / nurture list in the destinations (`data/destinations.duckdb`).
"""

from __future__ import annotations

import time
from collections import Counter

import duckdb

from martech_os import config
from martech_os.activation.assign import Experiment, assign, candidates
from martech_os.activation.sync import rollback, sync
from martech_os.result import StepResult


def write_assignments(con: duckdb.DuckDBPyConnection) -> Counter:
    frame = assign(candidates(con), Experiment.from_rules())
    con.execute("create schema if not exists activation")
    con.register("frame", frame)
    con.execute("create or replace table activation.assignments as select * from frame")
    con.unregister("frame")
    return Counter(frame["arm"])


def run(dry_run: bool = False, rollback_batch: str | None = None) -> StepResult:
    started = time.perf_counter()
    with duckdb.connect(str(config.warehouse_path())) as con:
        if rollback_batch:
            report = rollback(con, config.destinations_path(), rollback_batch)
            return StepResult(
                "ok",
                f"rolled back {rollback_batch}: {report.fields_changed:,} values restored in "
                f"{report.destination} → logged as {report.batch_id}",
            )
        arms = write_assignments(con)
        crm, esp = sync(con, config.destinations_path(), dry_run=dry_run)

    eligible = arms["treatment"] + arms["holdout"]
    verb = "would change" if dry_run else "changed"
    detail = (
        f"{eligible:,} eligible → {arms['treatment']:,} AI nurture / {arms['holdout']:,} holdout "
        f"(stratified by score decile) · {arms['not_eligible']:,} not eligible · "
        f"CRM {crm.records_changed:,} leads {verb} (ai_* fields only, sales fields untouched) · "
        f"ESP ai_nurture +{sum(c['after_value'] == 'member' for c in esp.changes):,} "
        f"({esp.blocked_by_consent} blocked by the consent gate) · "
        f"{'dry run' if dry_run else f'batches {crm.batch_id}, {esp.batch_id}'} · "
        f"{time.perf_counter() - started:.0f}s"
    )
    return StepResult("ok", detail)
