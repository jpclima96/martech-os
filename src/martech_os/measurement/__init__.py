"""L5 — Measurement. See README.md in this folder."""

from __future__ import annotations

from martech_os.layers import BY_KEY
from martech_os.result import StepResult, pending


def run() -> StepResult:
    return pending(
        BY_KEY["measure"].roadmap_step,
        "pre-registered holdout analysis that must recover the planted effect",
    )
