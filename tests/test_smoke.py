"""The skeleton pipeline runs end to end and the CLI exposes every layer."""

import duckdb
from typer.testing import CliRunner

from martech_os.cli import app
from martech_os.layers import LAYERS

runner = CliRunner()


def test_help_lists_every_layer_command():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for layer in LAYERS:
        assert layer.key in result.output


def test_status_shows_all_layers():
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0
    for layer in LAYERS:
        assert layer.name in result.output


def test_demo_runs_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("MOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MOS_SCALE", "tiny")
    monkeypatch.delenv("MOS_DUCKDB_PATH", raising=False)
    monkeypatch.delenv("MOS_TRUTH_PATH", raising=False)

    result = runner.invoke(app, ["demo"])

    assert result.exit_code == 0, result.output
    assert "6 ok" in result.output and "0 failed" in result.output  # L0–L5 implemented
    assert "the loop closes" in result.output and "L0 respond" in result.output
    assert "Scorecard" in result.output and "identity: lead records" in result.output
    assert "L5 measure" in result.output and "95% CI covers the true effect" in result.output
    warehouse = tmp_path / "warehouse.duckdb"
    assert warehouse.exists(), "the transform layer should build the DuckDB warehouse"
    # Same connection config as dbt-duckdb, which keeps the file open in-process (later layers
    # read the warehouse the same way).
    with duckdb.connect(str(warehouse)) as con:
        (rows,) = con.execute("select count(*) from seeds.stack_layers").fetchone()
        (raw_tables,) = con.execute(
            "select count(*) from duckdb_tables() where schema_name = 'raw'"
        ).fetchone()
    assert rows == len(LAYERS)
    assert raw_tables >= 6  # 5 sources + quarantine (+ audits)


def test_contracts_check_passes():
    result = runner.invoke(app, ["contracts", "check"])
    assert result.exit_code == 0, result.output
