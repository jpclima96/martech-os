"""The five layers of the AI marketing stack, plus the simulated world that feeds them.

Single source of truth for layer metadata: the CLI, the docs status table and the dbt seed
`stack_layers.csv` are checked against this registry by the test suite.
Layer definitions follow "The AI Marketing Stack" (Rework, 2026).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Layer:
    key: str  # CLI sub-command
    number: int  # 0 = simulated world (not part of the stack itself)
    name: str
    job: str
    module: str  # Python module implementing the layer
    roadmap_step: int  # step of docs/roadmap.md that delivers it
    pitfall: str  # the article's pitfall this layer is designed to avoid


LAYERS: tuple[Layer, ...] = (
    Layer(
        key="simulate",
        number=0,
        name="Simulated world",
        job=(
            "Generate a realistic SMB business with planted causal truth"
            " and planted data-quality traps"
        ),
        module="martech_os.simulator",
        roadmap_step=1,
        pitfall="Clean demo data hides real-world problems",
    ),
    Layer(
        key="collect",
        number=1,
        name="Data collection",
        job="Capture events and records with consent and validate them against data contracts",
        module="martech_os.collection",
        roadmap_step=1,
        pitfall="Skipping governance",
    ),
    Layer(
        key="transform",
        number=2,
        name="Customer record",
        job="Unify one governed profile per person in the warehouse with dbt",
        module="martech_os.warehouse",
        roadmap_step=2,
        pitfall="Buying models before fixing data",
    ),
    Layer(
        key="score",
        number=3,
        name="Models",
        job="Predict which leads will convert",
        module="martech_os.scoring",
        roadmap_step=3,
        pitfall="Scores nobody uses",
    ),
    Layer(
        key="activate",
        number=4,
        name="Activation",
        job="Sync scores into CRM and email with controlled write-back",
        module="martech_os.activation",
        roadmap_step=4,
        pitfall="Overwriting the CRM",
    ),
    Layer(
        key="measure",
        number=5,
        name="Measurement",
        job="Measure incremental impact with a pre-registered holdout and feed results back",
        module="martech_os.measurement",
        roadmap_step=5,
        pitfall="Measuring without a holdout",
    ),
)

BY_KEY: dict[str, Layer] = {layer.key: layer for layer in LAYERS}


def label(layer: Layer) -> str:
    """Short label used in CLI output, e.g. 'L2 transform' or 'L0 simulate'."""
    return f"L{layer.number} {layer.key}"
