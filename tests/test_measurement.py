"""L5 — the estimators on data with a known effect, the pre-registered stops, and the run on a loop.

The estimator tests need no world: each draws an experiment whose true effect is set by the test.
The loop tests run `measurement.run()` on the tiny world that went through the whole loop.
"""

import numpy as np
import pandas as pd
import pytest
from conftest import data_env

from martech_os.measurement.analysis import (
    analyse,
    difference_in_means,
    heterogeneity,
    lin_adjusted,
    srm,
    stratified_difference,
)

BASELINE = np.linspace(0.20, 0.02, 10)  # conversion by stratum, top of the score first
UPLIFT = np.linspace(0.01, 0.05, 10)


def experiment(rng: np.random.Generator, n: int = 2_000, holdout: float = 0.3) -> pd.DataFrame:
    stratum = rng.integers(1, 11, n)
    treated = (rng.random(n) >= holdout).astype(float)
    p = BASELINE[stratum - 1] + treated * UPLIFT[stratum - 1]
    return pd.DataFrame(
        {"stratum": stratum, "treated": treated, "converted": (rng.random(n) < p).astype(float)}
    )


def true_effect(frame: pd.DataFrame) -> float:
    """The design's effect on this sample: the mean uplift of its leads' strata."""
    return float(UPLIFT[frame["stratum"] - 1].mean())


def test_the_stratified_ci_covers_the_true_effect_95_percent_of_the_time():
    rng = np.random.default_rng(0)
    hits = []
    for _ in range(200):
        frame = experiment(rng)
        estimate = stratified_difference(frame)
        hits.append(estimate.ci_low <= true_effect(frame) <= estimate.ci_high)
    # 200 draws: the coverage of a correct 95% interval lands in [0.91, 0.98] with ~99% probability
    assert 0.91 <= np.mean(hits) <= 0.98


def test_one_stratum_reduces_to_a_plain_difference_in_means():
    frame = experiment(np.random.default_rng(1)).assign(stratum=1)
    stratified, plain = stratified_difference(frame), difference_in_means(frame)
    assert stratified.effect == pytest.approx(plain.effect)
    assert stratified.se == pytest.approx(plain.se)


def test_the_lin_estimate_is_the_treatment_coefficient_with_hc2_errors():
    rng = np.random.default_rng(2)
    n = 1_500
    frame = pd.DataFrame(
        {"stratum": rng.integers(1, 4, n), "treated": (rng.random(n) < 0.7).astype(float),
         "x": rng.normal(size=n)}
    )  # fmt: skip
    frame["converted"] = 0.5 * frame["x"] + 0.3 * frame["treated"] + rng.normal(size=n)
    estimate = lin_adjusted(frame, covariates=("x",))

    # By hand: [1, T, x̃, T·x̃, stratum dummies], HC2 sandwich with leverage h_ii.
    x = frame["x"] - frame["x"].mean()
    t = frame["treated"].to_numpy()
    dummies = pd.get_dummies(frame["stratum"], drop_first=True, dtype=float).to_numpy()
    design = np.column_stack([np.ones(n), t, x, t * x, dummies])
    y = frame["converted"].to_numpy()
    bread = np.linalg.inv(design.T @ design)
    beta = bread @ design.T @ y
    residual = y - design @ beta
    leverage = np.einsum("ij,jk,ik->i", design, bread, design)
    meat = design.T @ (design * (residual**2 / (1 - leverage))[:, None])
    covariance = bread @ meat @ bread
    assert estimate.effect == pytest.approx(beta[1])
    assert estimate.se == pytest.approx(np.sqrt(covariance[1, 1]))
    # …and the adjustment pays: x explains part of y, so the interval is narrower.
    assert estimate.se < difference_in_means(frame).se


def test_cochrans_q_separates_a_gradient_from_noise():
    flat = pd.DataFrame({"effect": [0.03, 0.031, 0.029, 0.03], "se": [0.01] * 4})
    steep = pd.DataFrame({"effect": [0.00, 0.02, 0.06, 0.10], "se": [0.01] * 4})
    assert heterogeneity(flat)[1] > 0.5
    assert heterogeneity(steep)[1] < 0.001


def test_a_sample_ratio_mismatch_is_flagged():
    frame = experiment(np.random.default_rng(3), holdout=0.5)
    assert srm(frame, holdout_share=0.3) < 0.001
    assert srm(experiment(np.random.default_rng(4)), holdout_share=0.3) > 0.001


# -- on the loop ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def measured(loop):
    from martech_os.measurement import run

    world = loop["world"]
    with data_env(world.root):
        result = run()
    assert result.status == "ok", result.detail
    return world, result


def test_the_run_writes_its_tables_and_the_memo(measured):
    world, result = measured
    tables = {
        name
        for (name,) in world.warehouse(
            "select table_name from information_schema.tables where table_schema = 'measurement'"
        )
    }
    assert tables == {
        "checks", "balance", "estimates", "effects_by_decile", "naive", "targeting_policy",
        "retraining_set",
    }  # fmt: skip
    reports = world.root / "reports"
    memo = (reports / "experiment_report.md").read_text()
    for section in ("## Checks (before reading outcomes)", "## Result", "## Targeting"):
        assert section in memo
    assert {p.name for p in reports.glob("*.png")} == {
        "effect_naive_vs_incremental.png", "effect_by_decile.png", "targeting_policies.png",
    }  # fmt: skip
    assert "SRM ok" in result.detail


def test_exactly_one_policy_is_recommended_and_retraining_flags_the_treated(measured):
    world, _ = measured
    assert (
        world.warehouse(
            "select count(*) filter (where recommended) from measurement.targeting_policy"
        )[0][0]
        == 1
    )
    mislabelled = world.warehouse("""
        select count(*) from measurement.retraining_set
        where usable_as_untreated = (arm = 'treatment') or treated != (arm = 'treatment')""")[0][0]
    assert mislabelled == 0


def test_the_naive_top_of_score_number_overstates_the_effect(measured):
    world, _ = measured
    naive = world.warehouse("select nurtured_top_score_vs_everyone_else from measurement.naive")
    primary = world.warehouse(
        "select effect from measurement.estimates where method = 'stratified'"
    )
    assert naive[0][0] > primary[0][0]


def test_the_scorecard_grades_the_measurement(measured):
    from martech_os.measurement import scorecard

    world, _ = measured
    with data_env(world.root):
        checks = {c.name: c for c in scorecard.build(world.warehouse_path, world.truth_path)}
    for name in (
        "95% CI covers the true effect",
        "variance reduction",
        "effect by decile vs true uplift",
        "recommended policy vs top of score",
    ):
        assert checks[name].layer == "L5 measure"
    assert checks["95% CI covers the true effect"].passed is not None


def test_a_broken_randomisation_stops_the_analysis(loop, tmp_path):
    """Pre-registered: with an SRM, no effect is reported — the run fails instead."""
    from martech_os.measurement import run

    replica = loop["world"].copy_warehouse(tmp_path / "srm")
    # Half the treatment arm "lost" to the holdout: a 70/30 design now reads ~35/65.
    replica.warehouse("""
        update marts.fct_experiment set arm = 'holdout'
        where arm = 'treatment' and hash(lead_id) % 2 = 0""")
    with data_env(replica.root):
        import duckdb

        from martech_os import config

        with duckdb.connect(str(config.warehouse_path())) as con:
            analysis = analyse(con)
        result = run()
    assert analysis.status == "srm_failed" and not analysis.estimates
    assert result.status == "failed" and "sample-ratio mismatch" in result.detail
    assert replica.warehouse("select count(*) from information_schema.tables "
                             "where table_schema = 'measurement' "
                             "and table_name = 'estimates'")[0][0] == 0  # fmt: skip
