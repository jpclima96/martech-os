"""L4 and the world's response — randomisation, write-back rules, and a loop that really closes.

One tiny world is driven through the whole loop: simulate → collect → transform → score → activate
→ the world responds → collect → transform. Tests that change destination state work on copies.
"""

import hashlib
import json
import shutil

import duckdb
import pytest
from conftest import World, data_env

from martech_os.activation.assign import Experiment, assign, candidates
from martech_os.activation.sync import WriteBackViolation, check_writable, rollback, sync


@pytest.fixture(scope="module")
def loop(tmp_path_factory):
    from martech_os.activation import run as activate
    from martech_os.collection import run as collect
    from martech_os.scoring import run as score
    from martech_os.simulator import run as simulate
    from martech_os.simulator.respond import run as respond
    from martech_os.warehouse import run as transform

    root = tmp_path_factory.mktemp("loop")
    state = {}
    with data_env(root):
        for step in (simulate, collect, transform, score, activate):
            result = step()
            assert result.status == "ok", result.detail
        world = World(root)
        state["labels_before"] = world.warehouse(
            "select count(converted_60d) from marts.fct_experiment"
        )[0][0]
        for step in (respond, collect, transform):
            result = step()
            assert result.status == "ok", result.detail
    state["world"] = world
    return state


@pytest.fixture
def copy(loop, tmp_path):
    """The loop's warehouse and destinations, copied so a test may change them."""
    world = loop["world"]
    replica = world.copy_warehouse(tmp_path / "copy")
    shutil.copy(world.root / "destinations.duckdb", tmp_path / "copy" / "destinations.duckdb")
    return replica


def test_assignment_is_deterministic_and_reproducible_from_the_salt(loop):
    with duckdb.connect(str(loop["world"].warehouse_path)) as con:
        frame = candidates(con)
    first, second = assign(frame, Experiment.from_rules()), assign(frame, Experiment.from_rules())
    assert first.equals(second)
    salt = Experiment.from_rules().salt
    row = first.iloc[0]
    assert row["assignment_key"] == hashlib.sha256(f"{salt}:{row['lead_id']}".encode()).hexdigest()


def test_randomisation_is_stratified_by_score_decile(loop):
    share = Experiment.from_rules().holdout_share
    rows = loop["world"].warehouse("""
        select stratum, count(*) filter (where arm = 'holdout'), count(*)
        from activation.assignments where arm in ('treatment', 'holdout') group by 1""")
    assert len(rows) == 10
    for _, holdout, total in rows:
        assert holdout == round(share * total)


def test_only_eligible_leads_are_randomised(loop):
    wrong = loop["world"].warehouse("""
        select count(*) from activation.assignments as a
        join marts.fct_leads as l using (lead_id)
        where (a.arm = 'not_eligible') = l.is_eligible_for_nurture""")[0][0]
    assert wrong == 0


def test_the_stack_cannot_write_fields_it_does_not_own():
    check_writable("crm", ["ai_lead_score", "ai_nurture_arm"])
    with pytest.raises(WriteBackViolation, match="owner"):
        check_writable("crm", ["ai_lead_score", "owner"])


def test_sales_fields_are_never_touched(loop):
    rows = loop["world"].warehouse(
        "select batch_id, protected_before, protected_after from activation.sync_batches"
    )
    assert rows and all(before == after for _, before, after in rows)


def test_a_resync_respects_unsubscribes_and_then_changes_nothing(copy):
    """After the world responded, some nurtured leads unsubscribed: a re-sync takes exactly them
    off the list. A sync right after that has nothing left to do (idempotent)."""
    destinations = copy.root / "destinations.duckdb"
    with duckdb.connect(str(copy.warehouse_path)) as con:
        unsubscribed = {
            lead
            for (lead,) in con.execute("""
                select a.lead_id from activation.assignments as a
                join marts.dim_contacts as c on c.primary_lead_id = a.lead_id
                where a.arm = 'treatment' and c.unsubscribed_at is not null""").fetchall()
        }
        crm, esp = sync(con, destinations)
        removed = {c["record_key"] for c in esp.changes if c["after_value"] == "absent"}
        again = sync(con, destinations)
    assert crm.records_changed == 0
    assert removed == unsubscribed
    assert [r.records_changed for r in again] == [0, 0]


def test_rollback_restores_the_previous_state(copy):
    destinations = copy.root / "destinations.duckdb"

    def nurture_list():
        with duckdb.connect(str(destinations)) as dest:
            return dest.execute("select count(*) from esp.list_members").fetchall()[0][0]

    assert nurture_list() > 0
    with duckdb.connect(str(copy.warehouse_path)) as con:
        batches = dict(
            con.execute(
                "select destination, batch_id from activation.sync_batches where kind = 'sync' "
                "order by batch_id"
            ).fetchall()
        )
        rollback(con, destinations, batches["esp"])
        rollback(con, destinations, batches["crm"])
    assert nurture_list() == 0
    with duckdb.connect(str(destinations)) as dest:
        scored = dest.execute("select count(ai_lead_score) from crm.leads").fetchall()[0][0]
    assert scored == 0  # the first sync filled empty fields; rolling it back empties them again
    with (
        pytest.raises(ValueError, match="already rolled back"),
        duckdb.connect(str(copy.warehouse_path)) as con,
    ):
        rollback(con, destinations, batches["crm"])


def test_the_consent_gate_blocks_a_lead_whose_consent_was_withdrawn(copy):
    destinations = copy.root / "destinations.duckdb"
    with duckdb.connect(str(copy.warehouse_path)) as con:
        lead = con.execute(
            "select lead_id from activation.assignments where arm = 'treatment' order by 1 limit 1"
        ).fetchall()[0][0]
        con.execute(
            "update marts.dim_contacts set consent_marketing = false where primary_lead_id = ?",
            [lead],
        )
        _, esp = sync(con, destinations)
    blocked = {c["record_key"] for c in esp.changes if c["field"] == "consent_gate"}
    assert lead in blocked
    assert esp.blocked_by_consent == len(blocked)
    with duckdb.connect(str(destinations)) as dest:
        on_list = dest.execute(
            "select count(*) from esp.list_members where lead_id = ?", [lead]
        ).fetchall()[0][0]
    assert on_list == 0


def test_phase_one_files_are_untouched_by_the_response(loop):
    root = loop["world"].landing
    manifest = json.loads((root / "_manifest.json").read_text())
    for rel, meta in manifest["files"].items():
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == meta["sha256"], rel


def test_the_world_reacts_to_the_esp_list_not_to_the_intent(loop):
    world = loop["world"]
    with duckdb.connect(str(world.root / "destinations.duckdb"), read_only=True) as dest:
        listed = {
            lead for (lead,) in dest.execute("select lead_id from esp.list_members").fetchall()
        }
    treated = {
        lead
        for (lead,) in world.truth("""
            select o.primary_lead_id from realised_assignment as r
            join lead_outcomes as o using (person_id) where r.treated""")
    }
    assert treated == listed
    arms = dict(world.warehouse("select arm, count(*) from activation.assignments group by 1"))
    assert len(listed) == arms["treatment"]  # nobody blocked in a clean run


def test_a_lead_taken_off_the_list_is_control_for_the_world(loop, tmp_path):
    """The world reacts to the destination: remove a treated lead from the ESP list and respond
    again — that lead now realises its no-nurture outcome."""
    from martech_os.simulator.respond import respond

    source = loop["world"].root
    root = tmp_path / "world"
    shutil.copytree(source, root, ignore=shutil.ignore_patterns("warehouse.duckdb*"))
    with duckdb.connect(str(root / "destinations.duckdb")) as dest:
        lead = dest.execute("select min(lead_id) from esp.list_members").fetchall()[0][0]
        dest.execute("delete from esp.list_members where lead_id = ?", [lead])
    with data_env(root):
        summary = respond()
    replica = World(root)
    treated = replica.truth(f"""
        select r.treated from realised_assignment as r
        join identity_map as i on i.person_id = r.person_id
        where i.record_type = 'crm_lead_id' and i.record_id = '{lead}'""")
    assert treated == [(False,)]
    assert summary["treated"] == len(
        replica.truth("select person_id from realised_assignment where treated")
    )


def test_outcomes_appear_only_after_the_response_and_match_the_truth(loop):
    world = loop["world"]
    assert loop["labels_before"] == 0
    observed = dict(world.warehouse("""
        select lead_id, converted_60d from marts.fct_experiment
        where arm != 'not_assigned'"""))  # fmt: skip
    realised = dict(world.truth("""
        select o.primary_lead_id, r.y_realised from realised_assignment as r
        join lead_outcomes as o using (person_id)"""))  # fmt: skip
    assert observed and all(value is not None for value in observed.values())
    mismatches = [lead for lead, value in observed.items() if value != realised[lead]]
    assert mismatches == []


def test_scores_are_not_recomputed_after_the_response(loop):
    rows = loop["world"].warehouse("""
        select count(*) from ml.lead_scores as s
        join activation.assignments as a using (lead_id)
        where s.score != a.score""")[0][0]
    assert rows == 0


def test_scorecard_grades_the_experiment(loop):
    from martech_os.measurement import scorecard

    world = loop["world"]
    with data_env(world.root):
        checks = {c.name: c for c in scorecard.build(world.warehouse_path, world.truth_path)}
    assert checks["consent gate"].passed is True, checks["consent gate"].result
    assert checks["randomisation (SRM)"].passed is True, checks["randomisation (SRM)"].result
    assert "true effect to recover (L5)" in checks
