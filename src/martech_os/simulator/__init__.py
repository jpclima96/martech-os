"""L0 — Simulated world. See README.md in this folder."""

from __future__ import annotations

from martech_os.layers import BY_KEY
from martech_os.result import StepResult, pending


def run() -> StepResult:
    return pending(
        BY_KEY["simulate"].roadmap_step,
        "synthetic SMB business with planted causal truth and data-quality traps",
    )
