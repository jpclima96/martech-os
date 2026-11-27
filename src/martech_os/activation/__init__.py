"""L4 — Activation. See README.md in this folder."""

from __future__ import annotations

from martech_os.layers import BY_KEY
from martech_os.result import StepResult, pending


def run() -> StepResult:
    return pending(
        BY_KEY["activate"].roadmap_step,
        "reverse ETL into a simulated CRM and email tool under write-back rules",
    )
