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


def _run(key: str, **options: object) -> None:
    layer = BY_KEY[key]
    result = run_layer(layer, **{k: v for k, v in options.items() if v is not None})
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
def simulate(
    scale: str = typer.Option(None, help="full | small | tiny (default: $MOS_SCALE or full)."),
    seed: int = typer.Option(None, help="Random seed (default: $MOS_SEED or 42)."),
) -> None:
    """L0 — generate the synthetic business (planted truth + planted data-quality traps)."""
    _run("simulate", scale=scale, seed=seed)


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
def activate(
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would change; write nothing."),
    rollback: str = typer.Option(None, "--rollback", help="Undo a sync batch, e.g. B0001-crm."),
) -> None:
    """L4 — randomise eligible launch leads, then sync them into the CRM and ESP under rules."""
    _run("activate", dry_run=dry_run or None, rollback_batch=rollback)


@app.command()
def respond() -> None:
    """L0 phase 2 — the world reacts to what reached the ESP's nurture list (outcomes revealed)."""
    from martech_os.simulator.respond import run as respond_run

    result = respond_run()
    typer.echo(f"  {_ICON[result.status]} {'L0 respond':<13} {result.status:<8} {result.detail}")
    if result.failed:
        raise typer.Exit(code=1)


@app.command()
def measure() -> None:
    """L5 — analyse the pre-registered holdout and feed outcomes back."""
    _run("measure")


contracts_app = typer.Typer(
    help="Data contracts and docs generated from tracking/tracking_plan.yaml.",
    no_args_is_help=True,
)
app.add_typer(contracts_app, name="contracts")


@contracts_app.command("generate")
def contracts_generate() -> None:
    """Regenerate tracking/contracts/ and docs/tracking-plan.md from the tracking plan."""
    from martech_os.collection.contracts import write_contracts, write_docs, write_utm_seed
    from martech_os.collection.plan import load_plan, load_utm_vocabulary

    plan = load_plan()
    written = write_contracts(plan)
    write_docs(plan)
    write_utm_seed(load_utm_vocabulary())
    typer.echo(
        f"  ✓ {len(written)} contracts + docs/tracking-plan.md + the UTM vocabulary seed "
        "generated from tracking/"
    )


@contracts_app.command("check")
def contracts_check() -> None:
    """Fail if contracts or docs drift from the tracking plan (used in CI)."""
    from martech_os.collection.contracts import check_contracts, check_docs, check_utm_seed
    from martech_os.collection.plan import load_plan, load_utm_vocabulary

    plan = load_plan()
    problems = check_contracts(plan) + check_docs(plan) + check_utm_seed(load_utm_vocabulary())
    for problem in problems:
        typer.echo(f"  ✗ {problem}")
    if problems:
        raise typer.Exit(code=1)
    typer.echo(f"  ✓ {len(plan.events)} contracts, the docs and the UTM seed match tracking/")


def _scorecard() -> bool:
    """Print the scorecard; False when a check failed or the data isn't there."""
    from martech_os.measurement import scorecard

    if not scorecard.available():
        typer.echo("  · no world yet: run `mos simulate`, `mos collect` and `mos transform` first")
        return False
    checks = scorecard.build()
    for line in scorecard.render(checks):
        typer.echo(line)
    return not any(check.passed is False for check in checks)


@app.command("scorecard")
def scorecard_command() -> None:
    """Compare what L1–L2 produced with the simulator's planted truth (evaluation only)."""
    typer.echo("Scorecard — the stack vs the planted truth\n")
    if not _scorecard():
        raise typer.Exit(code=1)


@app.command()
def demo() -> None:
    """Run the whole pipeline, layer by layer, stopping at the first failure."""
    typer.echo("Martech OS — running the full pipeline\n")
    results = run_all()
    for layer, result, followups in results:
        _print(layer, result)
        if followups:
            typer.echo("    ↳ the loop closes: the world responds to what L4 did")
        for step, outcome in followups:
            typer.echo(
                f"    {_ICON[outcome.status]} {step.label:<13} {outcome.status:<8} {outcome.detail}"
            )
    statuses = [r.status for _, r, _ in results]
    followup_failed = any(o.failed for _, _, f in results for _, o in f)
    counts = {s: statuses.count(s) for s in ("ok", "pending", "failed")}
    typer.echo(
        f"\n{counts['ok']} ok · {counts['pending']} pending · {counts['failed']} failed"
        f" ({len(LAYERS)} layers)"
    )
    if counts["failed"] or followup_failed:
        raise typer.Exit(code=1)
    if all(status == "ok" for status in statuses[:3]):
        typer.echo("\nScorecard — the stack vs the planted truth (evaluation only)\n")
        _scorecard()


if __name__ == "__main__":
    app()
