"""The layer registry is the single source of truth — the dbt seed and the modules must match it."""

import csv
from importlib import import_module

from martech_os import config
from martech_os.layers import LAYERS


def test_layers_are_the_simulator_plus_the_articles_five():
    assert [layer.number for layer in LAYERS] == [0, 1, 2, 3, 4, 5]


def test_every_layer_module_exposes_run():
    for layer in LAYERS:
        assert callable(import_module(layer.module).run), layer.module


def test_dbt_seed_matches_registry():
    seed = config.dbt_project_dir() / "seeds" / "stack_layers.csv"
    with seed.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    expected = [
        {
            "layer_number": str(layer.number),
            "layer_key": layer.key,
            "layer_name": layer.name,
            "job": layer.job,
            "python_module": layer.module,
            "roadmap_step": str(layer.roadmap_step),
            "pitfall": layer.pitfall,
        }
        for layer in LAYERS
    ]
    assert rows == expected
