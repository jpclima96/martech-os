"""L1 — the trap ledger is the oracle: collection must catch exactly what was planted."""

from conftest import data_env

from martech_os.collection import run as collect


def _ledger(world, trap):
    return {(s, d): n for s, d, n in world.truth(
        f"select source, detail, planted from trap_ledger where trap = '{trap}'")}  # fmt: skip


def test_quarantine_matches_the_trap_ledger_exactly(world):
    quarantined = {(s, r): n for s, r, n in world.warehouse(
        "select source, reason, count(*) from raw.quarantine group by all")}  # fmt: skip
    assert quarantined == _ledger(world, "malformed")


def test_every_record_is_accounted_for(world):
    for source, received, loaded, quarantined in world.warehouse(
        "select source, received, loaded, quarantined from raw._load_audit"
    ):
        assert received == loaded + quarantined, source
        assert received > 0, source


def test_utm_audit_matches_the_planted_tagging_errors(world):
    audited = {(s, f"{f}:{st}"): n for s, f, st, n in world.warehouse("""
        select system, field, status, sum(records) from raw._utm_audit
        where status in ('known_variant', 'unknown') group by all""")}  # fmt: skip
    assert audited == _ledger(world, "utm")


def test_raw_keeps_values_exactly_as_received(world):
    """Raw is not normalised: dirty UTMs and duplicate deliveries are still there for L2."""
    unknown = world.warehouse("""
        select count(*) from raw.crm_events
        where properties->>'utm_source' in ('facebok', 'gogle', 'linkdin')""")[0][0]
    assert unknown > 0
    duplicated = world.warehouse("""
        select count(*) from (select event_id from raw.email_events group by 1 having count(*) > 1)
    """)[0][0]
    assert (
        duplicated
        == _ledger(world, "duplicate_delivery")[("email", "same event_id delivered twice")]
    )


def test_ga4_params_can_be_unnested_like_bigquery(world):
    forms = dict(world.warehouse("""
        select p.value.string_value, count(*)
        from raw.ga4_events, unnest(event_params) as t(p)
        where event_name = 'generate_lead' and p.key = 'form_id'
        group by 1"""))  # fmt: skip
    assert set(forms) <= {"ebook", "newsletter", "demo_request", "free_trial"}
    assert sum(forms.values()) > 0


def test_late_ga4_rows_land_in_a_later_export(world):
    late = world.warehouse("""
        select count(*) from raw.ga4_events
        where _export_date > strptime(event_date, '%Y%m%d')::date""")[0][0]
    assert late == _ledger(world, "late_arrival")[("ga4", "arrives 1-3 days after it happened")]


def test_loading_twice_gives_the_same_tables(world):
    def snapshot():
        return world.warehouse("""
            select table_name, estimated_size from duckdb_tables()
            where schema_name = 'raw' order by 1""")

    before = snapshot()
    with data_env(world.root):
        assert collect().status == "ok"
    assert snapshot() == before


def test_parallel_and_serial_loads_are_identical(world, monkeypatch):
    """Validation fans out over worker processes; the result must not depend on how many."""

    def content():
        return {
            table: world.warehouse(f"select * exclude (_loaded_at) from raw.{table} order by all")
            for table in ("quarantine", "_load_audit")
        } | {"utm": world.warehouse("select * from raw._utm_audit order by all")}

    with data_env(world.root):
        monkeypatch.setenv("MOS_WORKERS", "1")
        assert collect().status == "ok"
        serial = content()
        monkeypatch.setenv("MOS_WORKERS", "3")
        assert collect().status == "ok"
    assert content() == serial
