"""Ground truth is quarantined: only the simulator (which writes it) and the measurement layer's
evaluation may read it. Every other layer must discover the world the way a real team would."""

from pathlib import Path

import martech_os

ALLOWED = {"simulator", "measurement"}
MARKERS = ("truth_path", "truth.duckdb", "lead_outcomes", "trap_ledger", "identity_map")


def test_only_the_simulator_and_measurement_can_see_the_truth():
    package = Path(martech_os.__file__).parent
    offenders = []
    for path in package.rglob("*.py"):
        rel = path.relative_to(package)
        if rel.parts[0] in ALLOWED or rel.name == "config.py":
            continue
        text = path.read_text(encoding="utf-8")
        offenders += [f"{rel}: {marker}" for marker in MARKERS if marker in text]
    assert offenders == []


def test_the_analysis_itself_never_reads_the_truth():
    """Inside L5, only the evaluation (scorecard) and the charts' reference line may: the estimate
    and the targeting recommendation must come from the warehouse alone."""
    measurement = Path(martech_os.__file__).parent / "measurement"
    for name in ("analysis.py", "feedback.py", "__init__.py"):
        text = (measurement / name).read_text(encoding="utf-8")
        assert not [m for m in (*MARKERS, "as truth", "truth_deferred") if m in text], name
