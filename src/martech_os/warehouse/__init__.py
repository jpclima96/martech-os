"""L2 — Customer record. Runs the dbt project in `warehouse/dbt` against the local DuckDB warehouse.

See `warehouse/README.md` for the modelling design.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager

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


def run() -> StepResult:
    from dbt.cli.main import dbtRunner  # heavy import, only when the layer actually runs

    project = config.dbt_project_dir()
    warehouse = config.warehouse_path()
    warehouse.parent.mkdir(parents=True, exist_ok=True)

    args = ["build", "--project-dir", str(project), "--profiles-dir", str(project)]
    args += ["--no-use-colors", "--quiet"]
    with _env(MOS_DUCKDB_PATH=str(warehouse), DO_NOT_TRACK="1"):
        outcome = dbtRunner().invoke(args)

    if not outcome.success:
        reason = outcome.exception or "one or more dbt nodes failed (run `make dbt` for details)"
        return StepResult("failed", f"dbt build failed — {reason}")

    nodes = getattr(outcome.result, "results", None) or []
    kinds = Counter(str(node.node.resource_type) for node in nodes)
    summary = ", ".join(
        f"{count} {kind}{'' if count == 1 else 's'}" for kind, count in sorted(kinds.items())
    )
    summary = summary or "no nodes"
    try:
        where = warehouse.relative_to(config.repo_root())
    except ValueError:
        where = warehouse
    return StepResult("ok", f"dbt build passed ({summary}) → {where}")
