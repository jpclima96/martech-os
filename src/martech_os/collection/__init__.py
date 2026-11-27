"""L1 — Data collection. See README.md in this folder and docs/data-contracts.md.

`run()` validates every record in the landing zone against the committed data contracts, loads
valid records unchanged into the warehouse's `raw` schema, quarantines the rest with a reason, and
audits the result (received = loaded + quarantined; UTM values outside the controlled vocabulary).
"""

from __future__ import annotations

import time

from martech_os import config
from martech_os.collection.contracts import check_contracts
from martech_os.collection.load import load_landing
from martech_os.collection.plan import default_plan, load_utm_vocabulary
from martech_os.collection.validate import ContractValidator
from martech_os.result import StepResult


def run() -> StepResult:
    landing = config.landing_dir()
    if not (landing / "_manifest.json").exists():
        return StepResult("failed", "no landing data — run `mos simulate` first")
    plan = default_plan()
    drift = check_contracts(plan)
    if drift:  # never validate against contracts that no longer match the plan
        return StepResult("failed", f"contracts drift from the tracking plan: {drift[0]}")

    started = time.perf_counter()
    report = load_landing(
        plan,
        ContractValidator(plan),
        load_utm_vocabulary(),
        landing,
        config.warehouse_path(),
    )
    received, loaded = sum(report.received.values()), sum(report.loaded.values())
    reasons = report.quarantined_by_reason()
    top = ", ".join(f"{reason} {n:,}" for reason, n in reasons.most_common(3))
    detail = (
        f"{received:,} received · {loaded:,} loaded · {report.total_quarantined:,} quarantined "
        f"({top}) · {report.utm_outside_vocabulary():,} UTM values outside the vocabulary · "
        f"{time.perf_counter() - started:.0f}s → raw schema"
    )
    if received != loaded + report.total_quarantined:  # reconciliation must hold, always
        return StepResult("failed", f"reconciliation broken: {detail}")
    return StepResult("ok", detail)
