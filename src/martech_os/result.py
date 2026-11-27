"""Outcome of running one layer of the pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Status = Literal["ok", "pending", "failed"]


@dataclass(frozen=True)
class StepResult:
    status: Status
    detail: str

    @property
    def failed(self) -> bool:
        return self.status == "failed"


def pending(step: int, what: str) -> StepResult:
    """Placeholder result for a layer that a later roadmap step will implement."""
    return StepResult("pending", f"not implemented yet — arrives in Step {step}: {what}")
