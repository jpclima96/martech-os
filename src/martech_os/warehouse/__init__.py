"""L2 — Customer record. Runs the dbt project in `warehouse/dbt` against the local DuckDB warehouse.

See `warehouse/README.md` for the modelling design and docs/identity-resolution.md for the identity
graph. This layer never reads the simulator's ground truth: how well it did is measured separately
by `mos scorecard` (martech_os.measurement.scorecard).
"""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import duckdb

from martech_os import config
from martech_os.result import StepResult


@contextmanager
def _env(**values: str) -> Iterator[None]:
    """Set environment variables for the dbt invocation only, then restore them."""
    previous = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for key, old in previous.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old


def dbt_build(*, full_refresh: bool = False, dbt_vars: dict[str, Any] | None = None,
              select: str | None = None) -> Any:  # fmt: skip
    """Invoke `dbt build` in-process against the configured warehouse; returns dbt's result."""
    from dbt.cli.main import dbtRunner  # heavy import, only when the layer actually runs

    project = config.dbt_project_dir()
    warehouse = config.warehouse_path()
    warehouse.parent.mkdir(parents=True, exist_ok=True)

    args = ["build", "--project-dir", str(project), "--profiles-dir", str(project)]
    args += ["--no-use-colors", "--quiet"]
    if full_refresh:
        args.append("--full-refresh")
    if dbt_vars:
        args += ["--vars", json.dumps(dbt_vars)]
    if select:
        args += ["--select", select]
    with _env(MOS_DUCKDB_PATH=str(warehouse), DO_NOT_TRACK="1"):
        return dbtRunner().invoke(args)


def _stats() -> str:
    """What the customer record looks like, read from the warehouse itself (never the truth)."""
    with duckdb.connect(str(config.warehouse_path())) as con:

        def one(sql: str) -> int:
            return int(con.execute(sql).fetchall()[0][0] or 0)

        contacts = one("select count(*) from marts.dim_contacts")
        lead_records = one("select count(*) from staging.stg_crm__leads")
        duplicates = one(
            "select (select count(*) from raw.crm_events) + (select count(*) from raw.email_events)"
            " - (select count(distinct event_id) from raw.crm_events)"
            " - (select count(distinct event_id) from raw.email_events)"
        )
        bots = one("select count(*) from intermediate.int_ga4__sessions where is_bot")
        subscriptions = one("select count(*) from staging.stg_billing__subscriptions")
        linked = one("select count(subscription_id) from marts.dim_accounts")
    return (
        f"{contacts:,} contacts from {lead_records:,} lead records · "
        f"{duplicates:,} duplicate deliveries removed · {bots:,} bot sessions filtered · "
        f"{linked:,}/{subscriptions:,} subscriptions linked"
    )


def run(full_refresh: bool = True) -> StepResult:
    """Build the warehouse. Full refresh by default: L1 reloads raw in full on every collect, so an
    incremental build on top of a re-simulated world would mix two worlds (see ADR 0007)."""
    outcome = dbt_build(full_refresh=full_refresh)
    if not outcome.success:
        reason = outcome.exception or "one or more dbt nodes failed (run `make dbt` for details)"
        return StepResult("failed", f"dbt build failed — {reason}")

    nodes = getattr(outcome.result, "results", None) or []
    kinds = Counter(str(node.node.resource_type) for node in nodes)
    summary = ", ".join(
        f"{count} {kind.replace('_', ' ')}{'' if count == 1 else 's'}"
        for kind, count in sorted(kinds.items())
    )
    summary = summary or "no nodes"
    try:
        where = config.warehouse_path().relative_to(config.repo_root())
    except ValueError:
        where = config.warehouse_path()
    try:
        stats = _stats()
    except duckdb.Error:
        stats = "marts not available"
    return StepResult("ok", f"dbt build passed ({summary}) · {stats} → {where}")
