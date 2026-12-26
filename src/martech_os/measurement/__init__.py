"""L5 — Measurement. Run the pre-registered analysis, feed the result back, write the memo.

See README.md in this folder, docs/experiment-design.md (the pre-registration) and
docs/results.md. The analysis reads the warehouse only; `scorecard.py` is the evaluation that
compares it with the simulator's truth.
"""

from __future__ import annotations

import time

import duckdb
import pandas as pd

from martech_os import config
from martech_os.measurement.analysis import analyse
from martech_os.measurement.feedback import policies, recommendation, retraining_set
from martech_os.measurement.report import write
from martech_os.result import StepResult

PP = 100.0
RESULTS = ("estimates", "effects_by_decile", "naive", "targeting_policy", "retraining_set")


def _write_tables(con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]) -> None:
    con.execute("create schema if not exists measurement")
    for name, frame in tables.items():
        con.register("frame", frame)
        con.execute(f"create or replace table measurement.{name} as select * from frame")
        con.unregister("frame")


def run() -> StepResult:
    started = time.perf_counter()
    with duckdb.connect(str(config.warehouse_path())) as con:
        analysis = analyse(con)
        checks = pd.DataFrame(
            [
                {"check": "sample ratio (χ²)", "value": analysis.srm_p,
                 "passed": analysis.status == "ok"},
                {"check": "max |standardised difference|",
                 "value": float(analysis.balance["standardised_difference"].abs().max()),
                 "passed": bool(analysis.balance["standardised_difference"].abs().max() < 0.1)},
            ]
        )  # fmt: skip
        if analysis.status != "ok":
            # No estimate from a broken randomisation — not even a stale one from an earlier run.
            for name in RESULTS:
                con.execute(f"drop table if exists measurement.{name}")
            _write_tables(con, {"checks": checks, "balance": analysis.balance})
            return StepResult(
                "failed",
                f"sample-ratio mismatch (χ² p = {analysis.srm_p:.2g}): randomisation broken — "
                "no effect reported, as pre-registered",
            )
        eligible = analysis.by_decile.set_index("score_decile")
        eligible_by_decile = eligible["n_treatment"] + eligible["n_holdout"]
        policy = policies(analysis, eligible_by_decile)
        from martech_os.measurement.analysis import load

        _, every = load(con)
        _write_tables(
            con,
            {
                "checks": checks,
                "balance": analysis.balance,
                "estimates": pd.DataFrame([e.row() for e in analysis.estimates]),
                "effects_by_decile": analysis.by_decile,
                "naive": pd.DataFrame([analysis.naive]),
                "targeting_policy": policy,
                "retraining_set": retraining_set(every),
            },
        )
    report = write(analysis, policy)

    primary = analysis.estimate("stratified")
    plain = analysis.estimate("difference in means")
    chosen, _ = recommendation(analysis)
    try:
        where = report.relative_to(config.repo_root())
    except ValueError:
        where = report
    detail = (
        f"SRM ok (p = {analysis.srm_p:.2f}) · effect {primary.effect * PP:+.2f} p.p. "
        f"[{primary.ci_low * PP:+.2f}, {primary.ci_high * PP:+.2f}] (stratified, CI "
        f"{1 - primary.se / plain.se:.0%} narrower than a plain difference) · naive "
        f"{analysis.naive['nurtured_vs_everyone_else'] * PP:+.2f} p.p. · gradient by decile: "
        f"{'yes' if analysis.has_gradient else 'no'} (Q p = {analysis.heterogeneity_p:.2f}) → "
        f"{chosen} · {time.perf_counter() - started:.0f}s → {where}"
    )
    return StepResult("ok", detail)
