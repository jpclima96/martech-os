"""L3 — Models. See README.md in this folder."""

from __future__ import annotations

from martech_os.layers import BY_KEY
from martech_os.result import StepResult, pending


def run() -> StepResult:
    return pending(
        BY_KEY["score"].roadmap_step,
        "lead propensity model with temporal validation and a model card",
    )
