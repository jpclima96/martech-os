"""L3 — the propensity score: no leakage, temporal validation, calibrated, deterministic.

Quality is checked on a `small` world (the `tiny` one has too few conversions to rank anything);
structure and determinism hold at any scale.
"""

import duckdb
import numpy as np
import pytest
from conftest import World, data_env

from martech_os.scoring import features as feature_mart
from martech_os.scoring.train import score, split, train


@pytest.fixture(scope="module")
def small_world(tmp_path_factory):
    from martech_os.collection import run as collect
    from martech_os.scoring import run as score_layer
    from martech_os.simulator import run as simulate
    from martech_os.warehouse import run as transform

    root = tmp_path_factory.mktemp("small_world")
    with data_env(root, scale="small"):
        for step in (simulate, collect, transform, score_layer):
            result = step()
            assert result.status == "ok", result.detail
    return World(root)


@pytest.fixture(scope="module")
def feature_frame(small_world):
    with duckdb.connect(str(small_world.warehouse_path)) as con:
        return feature_mart.load(con)


@pytest.fixture(scope="module")
def model(feature_frame):
    return train(feature_frame)


def test_training_is_deterministic(feature_frame, model):
    again = train(feature_frame)
    assert again.coefficients() == model.coefficients()
    first, second = score(model, feature_frame), score(again, feature_frame)
    assert np.array_equal(first["score"], second["score"])


def test_validation_is_strictly_later_than_training(feature_frame):
    history = feature_frame[feature_frame["cohort"] == "history"]
    is_train, is_valid = split(history)
    assert history.loc[is_train, "lead_date"].max() < history.loc[is_valid, "lead_date"].min()


def test_the_model_beats_the_rule_and_the_base_rate(model):
    logistic, rule = model.validation["logistic"], model.validation["rule"]
    assert logistic["roc_auc"] > rule["roc_auc"]
    assert logistic["brier"] < logistic["brier_base_rate"]  # better than predicting the average
    assert logistic["top_decile_lift"] > 1.5


def test_every_launch_lead_is_scored_once_with_reasons(small_world):
    leads, scored, deciles, reasons = small_world.warehouse("""
        select
            (select count(*) from marts.fct_leads where cohort = 'launch'),
            count(distinct lead_id), count(distinct decile), count(reason_1)
        from ml.lead_scores where cohort = 'launch'""")[0]
    assert scored == leads
    assert deciles == 10
    assert reasons > 0.9 * scored


def test_launch_behaviour_looks_like_history_before_the_decision(small_world):
    """Phase 1 must only *truncate* the launch cohort: pre-decision behaviour has the same
    distribution in both cohorts, or the score would face train/serve skew."""
    rates = dict(
        small_world.warehouse("""
        select cohort, avg(started_trial::int) from marts.fct_lead_features group by 1""")
    )
    assert abs(rates["history"] - rates["launch"]) < 0.04


def test_features_never_see_the_future(small_world, tmp_path):
    """Time travel: delete every raw record from a cut-off onwards and rebuild. The features of
    every lead decided before the cut-off must not change — so none can depend on later data."""
    from martech_os.warehouse import dbt_build

    copy = tmp_path / "world"
    replica = small_world.copy_warehouse(copy)
    cutoff = "2025-05-01 03:00:00+00"
    columns = """lead_id, cohort, form_id, company_size, role, acquisition_channel_group, sessions,
        page_views, engagement_seconds, pricing_page_views, days_active,
        first_seen_days_before_lead, emails_opened, emails_clicked, clicked_pricing, booked_demo,
        started_trial, repeat_form_fills"""
    query = f"""select {columns} from marts.fct_lead_features
        where decision_at < timestamptz '{cutoff}' order by lead_id"""
    before = replica.warehouse(query)
    assert len(before) > 100

    replica.warehouse(f"""
        delete from raw.ga4_events where to_timestamp(event_timestamp / 1000000)
            >= timestamptz '{cutoff}';
        delete from raw.crm_events where event_time >= timestamptz '{cutoff}';
        delete from raw.email_events where event_time >= timestamptz '{cutoff}';
        delete from raw.billing_events where event_time >= timestamptz '{cutoff}';""")
    with data_env(copy):
        assert dbt_build(full_refresh=True, select="+fct_lead_features").success
    assert replica.warehouse(query) == before


def test_scorecard_grades_the_score_out_of_time(small_world):
    from martech_os.measurement import scorecard

    built = scorecard.build(small_world.warehouse_path, small_world.truth_path)
    checks = {check.name: check for check in built}
    assert "out-of-time AUC on the launch cohort" in checks
    assert "propensity ≠ uplift (true τ by decile)" in checks
