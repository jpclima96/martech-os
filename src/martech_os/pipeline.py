"""Runs layers in order. Each layer module exposes `run() -> StepResult`."""

from __future__ import annotations

from importlib import import_module

from martech_os.layers import LAYERS, Layer
from martech_os.result import StepResult


def run_layer(layer: Layer, **options: object) -> StepResult:
    module = import_module(layer.module)
    try:
        return module.run(**options)
    except Exception as exc:  # surface any layer crash as a failed step, never a traceback dump
        return StepResult("failed", f"{type(exc).__name__}: {exc}")


def run_all() -> list[tuple[Layer, StepResult]]:
    """Run every layer in order and stop at the first failure (later layers depend on it)."""
    results: list[tuple[Layer, StepResult]] = []
    for layer in LAYERS:
        result = run_layer(layer)
        results.append((layer, result))
        if result.failed:
            break
    return results
