"""L1 — Data collection. See README.md in this folder."""

from __future__ import annotations

from martech_os.layers import BY_KEY
from martech_os.result import StepResult, pending


def run() -> StepResult:
    return pending(
        BY_KEY["collect"].roadmap_step,
        "tracking plan, data contracts, validation + quarantine, raw load",
    )
