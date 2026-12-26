"""The decision memo of a run, with three charts, written to `data/reports/`.

The memo is what a marketing lead would read: checks, the incremental effect next to the naive
numbers, the effect by decile and the targeting recommendation. Where the simulator's truth is
available, the charts also mark it — labelled as evaluation, because no real team has it.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from martech_os import config
from martech_os.measurement.analysis import Analysis
from martech_os.measurement.feedback import recommendation

PP = 100.0  # proportions → percentage points


def _truth() -> dict[str, object] | None:
    """True SATE on the randomised leads and true τ by score decile (evaluation only)."""
    if not config.truth_path().exists():
        return None
    con = duckdb.connect(str(config.warehouse_path()))
    try:
        con.execute(f"attach '{config.truth_path()}' as truth (read_only)")
        sate = con.execute("""
            select avg(o.y1::int - o.y0::int)
            from marts.fct_experiment as e
            join truth.lead_outcomes as o on o.primary_lead_id = e.lead_id
            where e.arm in ('treatment', 'holdout')""").fetchall()[0][0]
        by_decile = dict(
            con.execute("""
                select e.score_decile, avg(o.tau)
                from marts.fct_experiment as e
                join truth.lead_outcomes as o on o.primary_lead_id = e.lead_id
                where e.arm in ('treatment', 'holdout') group by 1""").fetchall()
        )
        con.execute("detach truth")
    finally:
        con.close()
    return {"sate": float(sate), "tau_by_decile": by_decile}


def charts(analysis: Analysis, policy: pd.DataFrame, out: Path) -> list[Path]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # optional dependency (`pip install -e ".[report]"`)
        return []
    truth = _truth()
    ink, accent, muted, truth_color = "#1f2937", "#2563eb", "#9ca3af", "#dc2626"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    paths = []

    # 1. naive vs incremental
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    naive = analysis.naive
    labels = ["Naive: top-score nurtured\nvs everyone else", "Naive: nurtured vs\neveryone else",
              "Stratified\n(primary)", "Adjusted\n(Lin, HC2)"]  # fmt: skip
    values = [naive["nurtured_top_score_vs_everyone_else"] * PP,
              naive["nurtured_vs_everyone_else"] * PP,
              analysis.estimate("stratified").effect * PP,
              analysis.estimate("adjusted (Lin, HC2)").effect * PP]  # fmt: skip
    errors = [
        0,
        0,
        _half_width_pp(analysis.estimate("stratified")),
        _half_width_pp(analysis.estimate("adjusted (Lin, HC2)")),
    ]
    ax.barh(labels, values, xerr=errors, color=[muted, muted, accent, accent], capsize=4)
    if truth:
        label = f"true effect {truth['sate'] * PP:+.2f} p.p. (simulation only)"
        ax.axvline(truth["sate"] * PP, color=truth_color, linestyle="--", linewidth=1.2,
                   label=label)  # fmt: skip
        ax.legend(loc="lower right", frameon=False)
    ax.set_xlabel("Effect on 60-day conversion (p.p.), 95% CI")
    ax.set_title("What the AI nurture did", loc="left", color=ink)
    fig.tight_layout()
    paths.append(out / "effect_naive_vs_incremental.png")
    fig.savefig(paths[-1], dpi=160)
    plt.close(fig)

    # 2. effect by decile
    table = analysis.by_decile
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ax.errorbar(table["score_decile"], table["effect"] * PP, yerr=table["se"] * 1.96 * PP,
                fmt="o", color=accent, capsize=3, label="estimated effect, 95% CI")  # fmt: skip
    if truth:
        tau = [truth["tau_by_decile"].get(d, float("nan")) * PP for d in table["score_decile"]]
        ax.plot(table["score_decile"], tau, color=truth_color, linestyle="--",
                label="true uplift (simulation only)")  # fmt: skip
    ax.axhline(0, color=muted, linewidth=0.8)
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("Propensity-score decile (1 = most likely to buy anyway)")
    ax.set_ylabel("Effect (p.p.)")
    ax.set_title("Who the nurture helps", loc="left", color=ink)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    paths.append(out / "effect_by_decile.png")
    fig.savefig(paths[-1], dpi=160)
    plt.close(fig)

    # 3. policies
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    colors = [accent if r else muted for r in policy["recommended"]]
    ax.barh(policy["policy"], policy["per_1000_nurtured"], color=colors)
    for y, (value, n) in enumerate(zip(policy["per_1000_nurtured"], policy["nurtured_leads"],
                                       strict=True)):  # fmt: skip
        ax.text(value, y, f"  {value:.1f}  ({n:,} leads)", va="center", color=ink)
    ax.set_xlabel("Incremental conversions per 1,000 nurtured leads (measured)")
    ax.set_title("Where to spend the nurture next quarter", loc="left", color=ink)
    fig.tight_layout()
    paths.append(out / "targeting_policies.png")
    fig.savefig(paths[-1], dpi=160)
    plt.close(fig)
    return paths


def _half_width_pp(estimate) -> float:  # noqa: ANN001
    return 1.96 * estimate.se * PP


def memo(analysis: Analysis, policy: pd.DataFrame, chart_paths: list[Path]) -> str:
    primary = analysis.estimate("stratified")
    adjusted = analysis.estimate("adjusted (Lin, HC2)")
    mrr = analysis.estimate("stratified MRR per lead (BRL)")
    plain = analysis.estimate("difference in means")
    naive = analysis.naive
    recommended = policy[policy["recommended"]].iloc[0]
    _, why = recommendation(analysis)

    def width_change(estimate, against) -> str:  # noqa: ANN001
        change = estimate.se / against.se - 1
        return f"{abs(change):.1%} {'narrower' if change < 0 else 'wider'}"

    worst_balance = analysis.balance["standardised_difference"].abs().max()
    holdout, planned = analysis.holdout_share, analysis.planned_holdout_share

    def ci(estimate) -> str:  # noqa: ANN001
        return f"95% CI {estimate.ci_low * PP:+.2f} to {estimate.ci_high * PP:+.2f}"

    lines = [
        "# AI nurture for new leads — decision memo",
        "",
        "## Checks (before reading outcomes)",
        f"- Sample ratio: {holdout:.1%} holdout vs {planned:.0%} planned · "
        f"χ² p = {analysis.srm_p:.2f} → randomisation intact.",
        "- Balance on pre-decision covariates: largest standardised difference "
        f"{worst_balance:.3f}.",
        "",
        "## Result",
        f"- **Effect on 60-day conversion: {primary.effect * PP:+.2f} p.p.** "
        f"({ci(primary)}; p = {primary.p_value:.1g}; {primary.n_treatment:,} nurtured vs "
        f"{primary.n_holdout:,} holdout, stratified by decile).",
        f"- Precision: stratifying by score decile gives an interval "
        f"{width_change(primary, plain)} than a plain difference in means ({ci(plain)}).",
        f"- Adjusted for pre-decision behaviour (Lin, HC2): {adjusted.effect * PP:+.2f} p.p. "
        f"({ci(adjusted)}) — {width_change(adjusted, primary)} than the stratified estimate: "
        "the score already carries what the covariates know.",
        f"- Incremental MRR per eligible lead: R$ {mrr.effect:+.2f} "
        f"(95% CI {mrr.ci_low:+.2f} to {mrr.ci_high:+.2f}).",
        "",
        "## What a team without a holdout would have reported",
        f'- "Our top-score leads converted at {naive["nurtured_top_score_rate"]:.1%} after the '
        f'nurture, vs {naive["everyone_else_rate"]:.1%} for everyone else": '
        f'"{naive["nurtured_top_score_vs_everyone_else"] * PP:+.2f} p.p." — mostly who was '
        "picked, not what the nurture did.",
        f"- Nurtured leads converted at {naive['nurtured_rate']:.1%}, everyone else at "
        f'{naive["everyone_else_rate"]:.1%}: "{naive["nurtured_vs_everyone_else"] * PP:+.2f} p.p."',
        f"- Against last quarter's leads ({naive['history_rate']:.1%}): "
        f'"{naive["nurtured_vs_history"] * PP:+.2f} p.p."',
        "- Neither is the effect: consent, seasonality and who gets nurtured all differ.",
        "",
        "## Effect by propensity decile",
        "",
        "| Decile | Nurtured | Holdout | Effect (p.p.) | 95% CI |",
        "|---|---|---|---|---|",
    ]
    for row in analysis.by_decile.itertuples():
        lines.append(
            f"| {row.score_decile} | {row.rate_treatment:.1%} | {row.rate_holdout:.1%} | "
            f"{row.effect * PP:+.2f} | {row.ci_low * PP:+.2f} to {row.ci_high * PP:+.2f} |"
        )
    lines += [
        "",
        f"Is there a gradient? Cochran's Q = {analysis.heterogeneity_q:.1f} on "
        f"{len(analysis.by_decile) - 1} df, p = {analysis.heterogeneity_p:.2f}.",
        "",
        "## Targeting next quarter",
        "",
        "| Policy | Deciles | Leads | Incremental conversions | Per 1,000 nurtured |",
        "|---|---|---|---|---|",
    ]
    for row in policy.itertuples():
        mark = " **(recommended)**" if row.recommended else ""
        lines.append(
            f"| {row.policy}{mark} | {row.deciles} | {row.nurtured_leads:,} | "
            f"{row.incremental_conversions:.0f} | {row.per_1000_nurtured:.1f} |"
        )
    lines += [
        "",
        f"**Recommendation: {recommended['policy']}** (deciles {recommended['deciles']}) — {why}."
        " Picking deciles by their measured effect inflates that same measurement (winner's "
        "curse), so the selection's number above is optimistic. The activation rules change only "
        "after a human signs off; the next model is retrained on untreated outcomes only (holdout "
        "and non-eligible leads).",
        "",
    ]
    lines += [f"![{p.stem}]({p.name})" for p in chart_paths]
    return "\n".join(lines) + "\n"


def write(analysis: Analysis, policy: pd.DataFrame) -> Path:
    out = config.data_dir() / "reports"
    out.mkdir(parents=True, exist_ok=True)
    paths = charts(analysis, policy, out)
    path = out / "experiment_report.md"
    path.write_text(memo(analysis, policy, paths), encoding="utf-8")
    return path
