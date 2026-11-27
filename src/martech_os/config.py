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
