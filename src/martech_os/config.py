"""Filesystem locations. Every path can be overridden with an environment variable.

Functions (not module constants) so tests and the CLI can redirect output at runtime.
"""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """Repository root (works for the editable install used by `make setup`)."""
    override = os.environ.get("MOS_REPO_ROOT")
    return Path(override) if override else Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    """Where generated data lives. Git-ignored and always regenerable."""
    override = os.environ.get("MOS_DATA_DIR")
    return Path(override) if override else repo_root() / "data"


def warehouse_path() -> Path:
    """The DuckDB file that plays the role of the warehouse."""
    override = os.environ.get("MOS_DUCKDB_PATH")
    return Path(override) if override else data_dir() / "warehouse.duckdb"


def dbt_project_dir() -> Path:
    return repo_root() / "warehouse" / "dbt"


def tracking_dir() -> Path:
    """L1 artefacts: tracking plan, UTM vocabulary and the generated data contracts."""
    return repo_root() / "tracking"


def contracts_dir() -> Path:
    return tracking_dir() / "contracts"


def docs_dir() -> Path:
    return repo_root() / "docs"


def landing_dir() -> Path:
    """Where source systems drop their exports — the simulator writes here, L1 reads from here."""
    return data_dir() / "landing"


def destinations_path() -> Path:
    """The simulated CRM and email tool (ESP) that L4 writes to — systems outside the warehouse."""
    override = os.environ.get("MOS_DESTINATIONS_PATH")
    return Path(override) if override else data_dir() / "destinations.duckdb"


def truth_path() -> Path:
    """Ground truth of the simulated world (planted effects, identity map, trap ledger).

    Only the simulator (which writes it) and the measurement layer's evaluation may read it —
    enforced by tests/test_architecture.py.
    """
    override = os.environ.get("MOS_TRUTH_PATH")
    return Path(override) if override else data_dir() / "truth.duckdb"
