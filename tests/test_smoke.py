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
    monkeypatch.delenv("MOS_DUCKDB_PATH", raising=False)

    result = runner.invoke(app, ["demo"])

    assert result.exit_code == 0, result.output
    assert "0 failed" in result.output
    warehouse = tmp_path / "warehouse.duckdb"
    assert warehouse.exists(), "the transform layer should build the DuckDB warehouse"
    # Same connection config as dbt-duckdb, which keeps the file open in-process (later layers
    # read the warehouse the same way).
    with duckdb.connect(str(warehouse)) as con:
        (rows,) = con.execute("select count(*) from main.stack_layers").fetchone()
    assert rows == len(LAYERS)
