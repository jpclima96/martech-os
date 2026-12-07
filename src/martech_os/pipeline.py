"""Runs layers in order. Each layer module exposes `run() -> StepResult`.

The loop is closed: once L4 has acted, the world responds (the simulator's phase 2) and the new
delivery flows through collection and the customer record again — so outcomes exist before L5
measures. The scores are not recomputed: they belong to the decision moment.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module

from martech_os.layers import LAYERS, Layer
from martech_os.result import StepResult


@dataclass(frozen=True)
class FollowUp:
    """A step that re-runs after a layer, e.g. the world's response after L4."""

    label: str
    module: str
    function: str = "run"


AFTER: dict[str, tuple[FollowUp, ...]] = {
    "activate": (
        FollowUp("L0 respond", "martech_os.simulator.respond"),
        FollowUp("L1 collect", "martech_os.collection"),
        FollowUp("L2 transform", "martech_os.warehouse"),
    ),
}


def _call(module: str, function: str = "run", **options: object) -> StepResult:
    try:
        target: Callable[..., StepResult] = getattr(import_module(module), function)
        return target(**options)
    except Exception as exc:  # surface any crash as a failed step, never a traceback dump
        return StepResult("failed", f"{type(exc).__name__}: {exc}")


def run_layer(layer: Layer, **options: object) -> StepResult:
    return _call(layer.module, **options)


def run_followups(layer: Layer) -> list[tuple[FollowUp, StepResult]]:
    out = []
    for step in AFTER.get(layer.key, ()):
        result = _call(step.module, step.function)
        out.append((step, result))
        if result.failed:
            break
    return out


def run_all() -> list[tuple[Layer, StepResult, list[tuple[FollowUp, StepResult]]]]:
    """Run every layer in order (with its follow-ups) and stop at the first failure."""
    results = []
    for layer in LAYERS:
        result = run_layer(layer)
        followups = run_followups(layer) if result.status == "ok" else []
        results.append((layer, result, followups))
        if result.failed or any(r.failed for _, r in followups):
            break
    return results
