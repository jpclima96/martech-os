"""The pre-registered analysis of the launch experiment (docs/experiment-design.md), in its order.

1. Checks before any outcome is read: sample-ratio mismatch and covariate balance. A failed SRM
   stops the analysis — an estimate from a broken randomisation is not reported.
2. Primary: the stratified difference in conversion (treatment − holdout), stratum-size weights,
   Neyman variance per stratum, 95% CI.
3. Variance reduction: Lin's regression adjustment (treatment × centred pre-decision covariates,
   stratum fixed effects) with HC2 robust errors — CUPED's idea generalised to several covariates.
   Reported next to the unadjusted estimate, never instead of it.
4. Heterogeneity: the effect in each score decile (the strata), with CIs.
5. The naive comparisons a team without a holdout would report, for contrast.
6. Secondary: incremental MRR per lead.

Intention-to-treat throughout: the arm is the assignment. This module reads the warehouse only.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import chi2, chisquare, norm

Z = norm.ppf(0.975)
SRM_ALPHA = 0.001
HETEROGENEITY_ALPHA = 0.05
COVARIATES = (
    "score",
    "pre_started_trial",
    "pre_booked_demo",
    "pre_pricing_page_views",
    "pre_emails_opened",
    "pre_sessions",
)


@dataclass(frozen=True)
class Estimate:
    method: str
    effect: float
    se: float
    n_treatment: int
    n_holdout: int

    @property
    def ci_low(self) -> float:
        return self.effect - Z * self.se

    @property
    def ci_high(self) -> float:
        return self.effect + Z * self.se

    @property
    def p_value(self) -> float:
        return float(2 * norm.sf(abs(self.effect / self.se))) if self.se > 0 else float("nan")

    def row(self) -> dict[str, object]:
        return {
            "method": self.method,
            "effect": self.effect,
            "se": self.se,
            "ci_low": self.ci_low,
            "ci_high": self.ci_high,
            "p_value": self.p_value,
            "n_treatment": self.n_treatment,
            "n_holdout": self.n_holdout,
        }


@dataclass
class Analysis:
    status: str
    srm_p: float
    holdout_share: float
    planned_holdout_share: float
    balance: pd.DataFrame
    estimates: list[Estimate] = field(default_factory=list)
    by_decile: pd.DataFrame | None = None
    heterogeneity_q: float = float("nan")
    heterogeneity_p: float = float("nan")
    naive: dict[str, float] = field(default_factory=dict)

    @property
    def has_gradient(self) -> bool:
        return self.heterogeneity_p < HETEROGENEITY_ALPHA

    def estimate(self, method: str) -> Estimate:
        return next(e for e in self.estimates if e.method == method)


# -- loading ------------------------------------------------------------------------------------


def load(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(the randomised leads, every launch lead) from the experiment mart."""
    every = con.execute("select * from marts.fct_experiment order by lead_id").df()
    every["converted"] = every["converted_60d"].astype("boolean").fillna(False).astype(float)
    every["mrr"] = np.where(every["converted"] > 0, every["mrr_brl"].astype(float).fillna(0), 0.0)
    randomised = every[every["arm"].isin(["treatment", "holdout"])].copy()
    randomised["treated"] = (randomised["arm"] == "treatment").astype(float)
    for column in ("pre_started_trial", "pre_booked_demo"):
        randomised[column] = randomised[column].astype(float)
    for column in ("pre_pricing_page_views", "pre_emails_opened", "pre_sessions"):
        randomised[column] = np.log1p(randomised[column].astype(float))
    return randomised.reset_index(drop=True), every


# -- checks ---------------------------------------------------------------------------------------


def srm(frame: pd.DataFrame, holdout_share: float) -> float:
    n = len(frame)
    observed = [int(frame["treated"].sum()), int(n - frame["treated"].sum())]
    return float(chisquare(observed, [n * (1 - holdout_share), n * holdout_share]).pvalue)


def balance(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column in COVARIATES:
        t = frame.loc[frame["treated"] == 1, column].astype(float)
        c = frame.loc[frame["treated"] == 0, column].astype(float)
        pooled = np.sqrt((t.var() + c.var()) / 2)
        rows.append(
            {
                "covariate": column,
                "mean_treatment": t.mean(),
                "mean_holdout": c.mean(),
                "standardised_difference": (t.mean() - c.mean()) / pooled if pooled else 0.0,
            }
        )
    return pd.DataFrame(rows)


# -- estimators -----------------------------------------------------------------------------------


def stratified_difference(
    frame: pd.DataFrame, outcome: str = "converted", stratum: str = "stratum",
    method: str = "stratified",
) -> Estimate:  # fmt: skip
    """Σ w_s (ȳ_T,s − ȳ_C,s), w_s = N_s / N; Var = Σ w_s² (s²_T,s / n_T,s + s²_C,s / n_C,s)."""
    effect, variance, total = 0.0, 0.0, len(frame)
    for _, group in frame.groupby(stratum):
        t = group.loc[group["treated"] == 1, outcome].astype(float)
        c = group.loc[group["treated"] == 0, outcome].astype(float)
        if len(t) < 2 or len(c) < 2:
            continue
        weight = len(group) / total
        effect += weight * (t.mean() - c.mean())
        variance += weight**2 * (t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
    return Estimate(method, float(effect), float(np.sqrt(variance)),
                    int(frame["treated"].sum()), int((frame["treated"] == 0).sum()))  # fmt: skip


def difference_in_means(frame: pd.DataFrame, outcome: str = "converted",
                        method: str = "difference in means") -> Estimate:  # fmt: skip
    t = frame.loc[frame["treated"] == 1, outcome].astype(float)
    c = frame.loc[frame["treated"] == 0, outcome].astype(float)
    se = np.sqrt(t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
    return Estimate(method, float(t.mean() - c.mean()), float(se), len(t), len(c))


def lin_adjusted(frame: pd.DataFrame, outcome: str = "converted",
                 covariates: tuple[str, ...] = COVARIATES) -> Estimate:  # fmt: skip
    """y = a + τ·T + Σ β·x̃ + Σ γ·T·x̃ + stratum FE, x̃ centred; τ is the ATE; HC2 errors."""
    x = frame[list(covariates)].astype(float)
    centred = x - x.mean()
    design = pd.DataFrame({"treated": frame["treated"].astype(float)})
    for column in covariates:
        design[column] = centred[column]
        design[f"treated_x_{column}"] = design["treated"] * centred[column]
    strata = pd.get_dummies(frame["stratum"], prefix="s", drop_first=True, dtype=float)
    design = sm.add_constant(pd.concat([design, strata], axis=1))
    fit = sm.OLS(frame[outcome].astype(float), design).fit(cov_type="HC2")
    return Estimate("adjusted (Lin, HC2)", float(fit.params["treated"]), float(fit.bse["treated"]),
                    int(frame["treated"].sum()), int((frame["treated"] == 0).sum()))  # fmt: skip


def by_decile(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for decile, group in frame.groupby("score_decile"):
        estimate = difference_in_means(group, method=f"decile {int(decile)}")
        t = group.loc[group["treated"] == 1, "converted"]
        c = group.loc[group["treated"] == 0, "converted"]
        rows.append({"score_decile": int(decile), "rate_treatment": t.mean(),
                     "rate_holdout": c.mean(), **estimate.row()})  # fmt: skip
    return pd.DataFrame(rows)


def heterogeneity(table: pd.DataFrame) -> tuple[float, float]:
    """Cochran's Q: do the decile effects differ more than their sampling error explains?

    The pre-registration targets deciles only "if the heterogeneity analysis shows a gradient";
    this is that test (α = HETEROGENEITY_ALPHA)."""
    valid = table[table["se"] > 0]
    weights = 1 / valid["se"] ** 2
    pooled = float((weights * valid["effect"]).sum() / weights.sum())
    q = float((weights * (valid["effect"] - pooled) ** 2).sum())
    return q, float(chi2.sf(q, df=len(valid) - 1))


def naive(every: pd.DataFrame, history_rate: float) -> dict[str, float]:
    """What a team without a holdout would report."""
    nurtured = every["arm"] == "treatment"
    top = nurtured & every["score_decile"].isin([1, 2, 3])
    return {
        # what a propensity-targeting team would report: "the leads we nurtured, from the top of
        # the score, converted at X% vs Y% for everyone else" — mostly selection, not effect
        "nurtured_top_score_rate": float(every.loc[top, "converted"].mean()),
        "nurtured_top_score_vs_everyone_else": float(
            every.loc[top, "converted"].mean() - every.loc[~nurtured, "converted"].mean()
        ),
        "nurtured_rate": float(every.loc[nurtured, "converted"].mean()),
        "everyone_else_rate": float(every.loc[~nurtured, "converted"].mean()),
        "nurtured_vs_everyone_else": float(
            every.loc[nurtured, "converted"].mean() - every.loc[~nurtured, "converted"].mean()
        ),
        "history_rate": history_rate,
        "nurtured_vs_history": float(every.loc[nurtured, "converted"].mean() - history_rate),
    }


# -- the analysis -----------------------------------------------------------------------------


def analyse(con: duckdb.DuckDBPyConnection) -> Analysis:
    from martech_os.activation.assign import Experiment

    frame, every = load(con)
    planned = Experiment.from_rules().holdout_share
    if frame.empty or frame["converted_60d"].isna().all():
        raise ValueError("no observed outcomes yet: the response delivery has not been loaded")
    p = srm(frame, planned)
    result = Analysis(
        status="ok" if p > SRM_ALPHA else "srm_failed",
        srm_p=p,
        holdout_share=float((frame["treated"] == 0).mean()),
        planned_holdout_share=planned,
        balance=balance(frame),
    )
    if result.status != "ok":
        return result  # pre-registered: no estimate from a broken randomisation
    history_rate = float(
        con.execute(
            "select avg(converted_60d::int) from marts.fct_leads where cohort = 'history'"
        ).fetchall()[0][0]
    )
    result.estimates = [
        stratified_difference(frame),
        lin_adjusted(frame),
        difference_in_means(frame),
        stratified_difference(frame, outcome="mrr", method="stratified MRR per lead (BRL)"),
    ]
    result.by_decile = by_decile(frame)
    result.heterogeneity_q, result.heterogeneity_p = heterogeneity(result.by_decile)
    result.naive = naive(every, history_rate)
    return result
