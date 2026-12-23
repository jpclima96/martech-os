"""The feedback loop: from the measured effect back to targeting (L4) and training data (L3).

**Targeting policy.** Pre-declared (docs/experiment-design.md), in two steps:
1. Target only "if the heterogeneity analysis shows a gradient": Cochran's Q across deciles at
   α = 0.05. Without a detectable gradient, decile-level differences are sampling noise, and the
   recommendation is to nurture everyone eligible.
2. With a gradient, nurture the deciles whose effect is positive with ≥ 80% one-sided confidence.

Three policies are compared on the incremental conversions they would buy, from the measured
effect per decile: nurture everyone eligible, the top of the score (deciles 1–3 — what a
propensity-driven team would do), and the effect-based selection. Picking deciles by their
estimated effect inflates its own measured gain (winner's curse); the scorecard re-evaluates every
policy against the true uplift. The recommendation is written to `measurement.targeting_policy`;
changing `activation/rules.yaml` stays a human decision.

**Retraining data.** Launch-cohort outcomes include the nurture's effect, so a lead's outcome is
only "untreated" in the holdout and among non-eligible leads. The retraining set flags it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from martech_os.measurement.analysis import Analysis

POLICY_VERSION = "targeting_v1"
CONFIDENCE = 0.80
TOP_OF_SCORE = (1, 2, 3)
EVERYONE = "nurture everyone eligible"
TOP = "nurture the top of the score (deciles 1–3)"
SELECTED = f"nurture deciles with a positive effect at {CONFIDENCE:.0%} confidence"


def effect_selected_deciles(by_decile: pd.DataFrame) -> list[int]:
    keep = by_decile["effect"] / by_decile["se"] > norm.ppf(CONFIDENCE)
    return sorted(int(d) for d in by_decile.loc[keep, "score_decile"])


def recommendation(analysis: Analysis) -> tuple[str, str]:
    """(recommended policy, why) — the pre-registered rule."""
    if not analysis.has_gradient:
        return EVERYONE, (
            f"no detectable gradient across deciles (Cochran's Q p = "
            f"{analysis.heterogeneity_p:.2f}): decile differences are within sampling noise"
        )
    return SELECTED, f"deciles differ (Cochran's Q p = {analysis.heterogeneity_p:.3f})"


def policies(analysis: Analysis, eligible_by_decile: pd.Series) -> pd.DataFrame:
    """Incremental conversions each policy would buy, per quarter and per 1,000 nurtured leads."""
    effects = analysis.by_decile.set_index("score_decile")
    candidates = {
        EVERYONE: sorted(int(d) for d in effects.index),
        TOP: list(TOP_OF_SCORE),
        SELECTED: effect_selected_deciles(analysis.by_decile),
    }
    chosen, _ = recommendation(analysis)
    rows = []
    for name, deciles in candidates.items():
        n = float(eligible_by_decile.reindex(deciles).fillna(0).sum())
        gain = float(sum(effects.loc[d, "effect"] * eligible_by_decile.get(d, 0) for d in deciles))
        rows.append(
            {
                "policy": name,
                "deciles": ", ".join(str(d) for d in deciles) or "none",
                "nurtured_leads": int(n),
                "incremental_conversions": gain,
                "per_1000_nurtured": 1000 * gain / n if n else np.nan,
                "recommended": name == chosen,
                "version": POLICY_VERSION,
            }
        )
    return pd.DataFrame(rows)


def retraining_set(every: pd.DataFrame) -> pd.DataFrame:
    out = every[["person_id", "lead_id", "arm", "decision_at", "converted_60d"]].copy()
    out["treated"] = out["arm"] == "treatment"
    out["usable_as_untreated"] = out["arm"].isin(["holdout", "not_eligible"])
    return out
