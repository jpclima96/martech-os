"""L2 — the customer record is built, governed, and recovers the planted world.

The dbt project carries its own tests (generic, singular, unit tests, enforced contracts): they run
inside `dbt build`, so a passing build is the first assertion. The rest compares the warehouse with
the simulator's truth, through the same scorecard `mos scorecard` prints.
"""

import shutil

import pytest
from conftest import data_env
from typer.testing import CliRunner

from martech_os.cli import app
from martech_os.measurement import scorecard


@pytest.fixture(scope="module")
def checks(world):
    return {check.name: check for check in scorecard.build(world.warehouse_path, world.truth_path)}


def test_dbt_build_runs_models_tests_unit_tests_and_contracts(world):
    assert "unit test" in world.transform_detail
    contracts = world.warehouse("""
        select count(*) from duckdb_tables()
        where schema_name = 'marts' and table_name in ('dim_contacts', 'fct_leads', 'dim_accounts')
    """)[0][0]
    assert contracts == 3


@pytest.mark.parametrize(
    "name",
    [
        "quarantine = trap ledger",
        "reconciliation",
        "duplicate deliveries removed",
        "late GA4 rows kept",
        "CRM UTMs mapped to the vocabulary",
        "identity: lead records → person",
        "conversion label vs truth (Y0)",
    ],
)
def test_planted_world_is_recovered_exactly(checks, name):
    assert checks[name].passed is True, checks[name].result


def test_bots_are_filtered_without_hitting_humans(checks):
    result = checks["bot sessions filtered"].result
    assert result.startswith("precision 100.0%"), result


def test_subscriptions_reach_the_right_contact_beyond_a_naive_email_join(world, checks):
    linked = checks["subscriptions → right contact"]
    assert linked.passed is True, linked.result
    resolved, naive = (float(p.rstrip("%")) for p in _percentages(linked.result))
    assert resolved > naive


def _percentages(text):
    return [token for token in text.replace("(", " ").split() if token.endswith("%")]


def test_every_person_has_one_lead_row_and_one_decision_moment(world):
    rows, people, launch_labels = world.warehouse("""
        select count(*), count(distinct person_id),
               count(*) filter (where cohort = 'launch' and converted_60d is not null)
        from marts.fct_leads""")[0]
    assert rows == people
    assert launch_labels == 0


def _ga4_rows(warehouse):
    return warehouse("select count(*), count(distinct event_key) from staging.stg_ga4__events")[0]


def test_incremental_lookback_catches_late_rows_that_a_naive_increment_loses(world, tmp_path):
    """Load GA4 up to a cut-off export, then everything incrementally: with the lookback window the
    table equals a full refresh; without it, exactly the rows that arrived late across the cut-off
    are lost for good."""
    from conftest import World

    from martech_os.warehouse import dbt_build

    copy = tmp_path / "world"
    copy.mkdir()
    shutil.copy(world.warehouse_path, copy / "warehouse.duckdb")
    replica = World(copy)
    # The cut-off with the most late rows crossing it, so the test can't pass vacuously.
    cutoff, crossing = replica.warehouse("""
        select d.export_date, count(r.*)
        from (select distinct _export_date as export_date from raw.ga4_events) as d
        join raw.ga4_events as r
            on r._export_date > d.export_date
            and strptime(r.event_date, '%Y%m%d')::date < d.export_date
        group by 1 order by 2 desc, 1 limit 1""")[0]
    assert crossing > 0
    total = replica.warehouse("select count(*) from raw.ga4_events")[0][0]

    def load(lookback: int) -> tuple[int, int]:
        with data_env(copy):
            until = {"ga4_export_until": str(cutoff), "ga4_lookback_days": lookback}
            first = dbt_build(full_refresh=True, dbt_vars=until, select="stg_ga4__events")
            assert first.success
            latest = replica.warehouse("select max(event_date) from staging.stg_ga4__events")[0][0]
            rest = dbt_build(dbt_vars={"ga4_lookback_days": lookback}, select="stg_ga4__events")
            assert rest.success
        lost = replica.warehouse(f"""
            select count(*) from raw.ga4_events
            where _export_date > '{cutoff}'
              and strptime(event_date, '%Y%m%d')::date < '{latest}'""")[0][0]
        return _ga4_rows(replica.warehouse), lost

    (rows, keys), _ = load(lookback=3)
    assert rows == keys == total  # = a full refresh: nothing lost, nothing doubled

    (rows, keys), lost = load(lookback=0)
    assert lost > 0
    assert rows == keys == total - lost


def test_scorecard_command(world):
    with data_env(world.root):
        result = CliRunner().invoke(app, ["scorecard"])
    assert "identity: lead records → person" in result.output
    assert result.exit_code == 0, result.output
