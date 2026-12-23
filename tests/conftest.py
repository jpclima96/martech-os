"""Shared fixtures: one tiny simulated world — simulated, collected and transformed once."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb
import pytest

TINY_SEED = 7


@contextmanager
def data_env(data_dir: Path, scale: str = "tiny") -> Iterator[None]:
    """Point every path in martech_os.config at `data_dir` for the duration of the block."""
    keys = (
        "MOS_DATA_DIR",
        "MOS_SCALE",
        "MOS_DUCKDB_PATH",
        "MOS_TRUTH_PATH",
        "MOS_DESTINATIONS_PATH",
    )
    previous = {key: os.environ.get(key) for key in keys}
    os.environ["MOS_DATA_DIR"] = str(data_dir)
    os.environ["MOS_SCALE"] = scale
    for key in ("MOS_DUCKDB_PATH", "MOS_TRUTH_PATH", "MOS_DESTINATIONS_PATH"):
        os.environ.pop(key, None)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


class World:
    """A simulated + collected tiny world, with handles to its landing zone and databases."""

    def __init__(self, root: Path, transform_detail: str = "") -> None:
        self.root = root
        self.transform_detail = transform_detail
        self.landing = root / "landing"
        self.truth_path = root / "truth.duckdb"
        self.warehouse_path = root / "warehouse.duckdb"

    def truth(self, sql: str) -> list[tuple]:
        with duckdb.connect(str(self.truth_path), read_only=True) as con:
            return con.execute(sql).fetchall()

    def warehouse(self, sql: str) -> list[tuple]:
        with duckdb.connect(str(self.warehouse_path)) as con:
            return con.execute(sql).fetchall()

    def copy_warehouse(self, directory: Path) -> World:
        """A consistent copy of the warehouse in `directory`. The file may still be open in this
        process (dbt-duckdb keeps it), so flush the write-ahead log first or the copy is stale."""
        import shutil

        self.warehouse("checkpoint")
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.warehouse_path, directory / "warehouse.duckdb")
        return World(directory)


@pytest.fixture(scope="session")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[World]:
    from martech_os.collection import run as collect
    from martech_os.simulator import run as simulate
    from martech_os.warehouse import run as transform

    root = tmp_path_factory.mktemp("world")
    with data_env(root):
        assert simulate(seed=TINY_SEED).status == "ok"
        collected = collect()
        assert collected.status == "ok", collected.detail
        transformed = transform()
        assert transformed.status == "ok", transformed.detail
        yield World(root, transformed.detail)


@pytest.fixture(scope="session")
def loop(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """One tiny world driven through the whole loop: simulate → collect → transform → score →
    activate → the world responds → collect → transform. Shared by the L4 and L5 tests."""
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
