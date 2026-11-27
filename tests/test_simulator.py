"""L0 — the simulated world is deterministic, plants every trap, and honours the closed loop."""

import gzip
import json
from datetime import UTC, datetime

from conftest import TINY_SEED, data_env

from martech_os.simulator import run as simulate
from martech_os.simulator.traps import MALFORMATIONS


def _manifest(root):
    return json.loads((root / "landing" / "_manifest.json").read_text())["files"]


def test_same_seed_gives_byte_identical_exports(world, tmp_path):
    with data_env(tmp_path / "again"):
        assert simulate(seed=TINY_SEED).status == "ok"
    assert _manifest(tmp_path / "again") == _manifest(world.root)


def test_different_seed_gives_a_different_world(world, tmp_path):
    with data_env(tmp_path / "other"):
        assert simulate(seed=TINY_SEED + 1).status == "ok"
    assert _manifest(tmp_path / "other") != _manifest(world.root)


def test_every_malformation_class_is_planted(world):
    planted = {(s, d): n for s, d, n in world.truth(
        "select source, detail, planted from trap_ledger where trap = 'malformed'")}  # fmt: skip
    expected = {(source, reason) for source, reasons in MALFORMATIONS.items() for reason in reasons}
    assert set(planted) == expected
    assert all(n >= 2 for n in planted.values())


def test_world_traps_are_planted(world):
    traps = {
        (t, d) for t, d in world.truth("select trap, detail from trap_ledger where planted > 0")
    }
    for expected in [
        ("identity", "second form submission -> second lead record"),
        ("identity", "second device -> second client id"),
        ("bot", "bot sessions"),
        ("duplicate_delivery", "same event_id delivered twice"),
        ("late_arrival", "arrives 1-3 days after it happened"),
        ("consent", "marketing consent not recorded"),
    ]:
        assert expected in traps


def test_ga4_never_receives_personal_data(world):
    for path in (world.landing / "ga4").glob("*.jsonl.gz"):
        with gzip.open(path, "rt") as handle:
            assert "@" not in handle.read(), f"PII-like value found in {path.name}"


def test_nurture_uplift_vanishes_for_leads_who_would_buy_anyway(world):
    """High propensity != high uplift: the planted effect is a bell in intent."""
    (top, middle) = world.truth("""
        with ranked as (select tau, ntile(4) over (order by p0) as quartile from lead_outcomes)
        select avg(tau) filter (where quartile = 4), avg(tau) filter (where quartile = 2)
        from ranked""")[0]
    assert top < middle


def _decision_by(world, record_type):
    return dict(world.truth(f"""
        select m.record_id, o.decision_at from identity_map m
        join lead_outcomes o using (person_id)
        where m.record_type = '{record_type}' and o.cohort = 'launch'"""))  # fmt: skip


def _records(world, source):
    for path in (world.landing / source).glob("*.jsonl.gz"):
        with gzip.open(path, "rt") as handle:
            for line in handle:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue  # planted malformed_json


def test_phase_one_stops_at_the_decision_moment_for_launch_leads(world):
    """Closed loop: nothing a launch lead does after its decision may exist before the response."""
    by_lead = _decision_by(world, "crm_lead_id")
    by_cookie = _decision_by(world, "ga4_client_id")
    assert by_lead, "the tiny world must contain launch leads"
    after = []
    for event in _records(world, "crm"):
        lead = (event.get("properties") or {}).get("lead_id")
        moment = datetime.fromisoformat(event["event_time"].replace("Z", "+00:00"))
        if lead in by_lead and moment > by_lead[lead]:
            after.append(("crm", lead))
    for row in _records(world, "ga4"):
        cookie, ts = row.get("user_pseudo_id"), row.get("event_timestamp")
        late = isinstance(ts, int) and datetime.fromtimestamp(ts / 1e6, UTC) > by_cookie.get(
            cookie, datetime.max.replace(tzinfo=UTC)
        )
        if late:
            after.append(("ga4", cookie))
    assert after == []
