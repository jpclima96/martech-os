"""`mos` — command-line entry point. One sub-command per layer, plus `demo` and `status`."""

from __future__ import annotations

import typer

from martech_os.layers import BY_KEY, LAYERS, Layer, label
from martech_os.pipeline import run_all, run_layer
from martech_os.result import StepResult

app = typer.Typer(
    help="Martech OS — an AI marketing stack in five layers, with measurement built in.",
    no_args_is_help=True,
    add_completion=False,
)

_ICON = {"ok": "✓", "pending": "·", "failed": "✗"}


def _print(layer: Layer, result: StepResult) -> None:
    typer.echo(f"  {_ICON[result.status]} {label(layer):<13} {result.status:<8} {result.detail}")


def _run(key: str) -> None:
    layer = BY_KEY[key]
    result = run_layer(layer)
    _print(layer, result)
    if result.failed:
        raise typer.Exit(code=1)


@app.command()
def status() -> None:
    """Show the five layers, what each one does and which roadmap step delivers it."""
    typer.echo("Martech OS — layers (after 'The AI Marketing Stack', Rework 2026)\n")
    for layer in LAYERS:
        typer.echo(f"  {label(layer):<13} {layer.name:<18} step {layer.roadmap_step}  {layer.job}")


@app.command()
def simulate() -> None:
    """L0 — generate the synthetic business (planted truth + planted data-quality traps)."""
    _run("simulate")


@app.command()
def collect() -> None:
    """L1 — validate events against data contracts, quarantine bad ones, load raw tables."""
    _run("collect")


@app.command()
def transform() -> None:
    """L2 — build the customer record in the warehouse with dbt."""
    _run("transform")


@app.command()
def score() -> None:
    """L3 — score leads with the propensity model."""
    _run("score")


@app.command()
def activate() -> None:
    """L4 — sync scores into the CRM and email tool under write-back rules."""
    _run("activate")


@app.command()
def measure() -> None:
    """L5 — analyse the pre-registered holdout and feed outcomes back."""
    _run("measure")


@app.command()
def demo() -> None:
    """Run the whole pipeline, layer by layer, stopping at the first failure."""
    typer.echo("Martech OS — running the full pipeline\n")
    results = run_all()
    for layer, result in results:
        _print(layer, result)
    counts = {s: sum(r.status == s for _, r in results) for s in ("ok", "pending", "failed")}
    typer.echo(
        f"\n{counts['ok']} ok · {counts['pending']} pending · {counts['failed']} failed"
        f" ({len(LAYERS)} layers)"
    )
    if counts["failed"]:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
