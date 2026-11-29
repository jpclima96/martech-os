"""L3 — Models. A lead propensity score, trained and validated in time, written to `ml.*`.

See README.md in this folder, docs/model-card.md and ADR 0008. Reads the point-in-time feature
mart `marts.fct_lead_features`; never reads the simulator's truth (how well the score ranks the
real outcome is graded by `mos scorecard`).
"""

from __future__ import annotations

import json
import time

import duckdb
import pandas as pd

from martech_os import config
from martech_os.result import StepResult
from martech_os.scoring import features as feature_mart
from martech_os.scoring.train import MODEL_VERSION, TrainedModel, score, train


def models_dir():
    return config.data_dir() / "models"


def _write_tables(
    con: duckdb.DuckDBPyConnection, model: TrainedModel, scores: pd.DataFrame
) -> None:
    metrics = pd.DataFrame(
        [
            {"model_version": MODEL_VERSION, "split": "validation", "model": name, "metric": k,
             "value": v}
            for name, values in model.validation.items()
            for k, v in values.items()
        ]
    )  # fmt: skip
    tables = {
        "lead_scores": scores,
        "model_metrics": metrics,
        "calibration": model.calibration.assign(model_version=MODEL_VERSION),
        "gains": model.gains.assign(model_version=MODEL_VERSION),
    }
    con.execute("create schema if not exists ml")
    for name, frame in tables.items():
        con.register("frame", frame)
        con.execute(f"create or replace table ml.{name} as select * from frame")
        con.unregister("frame")


def _write_artifact(model: TrainedModel) -> None:
    directory = models_dir()
    directory.mkdir(parents=True, exist_ok=True)
    artifact = {
        "model_version": MODEL_VERSION,
        "algorithm": "logistic regression (L2), standardised features",
        "C": model.c,
        "train_window": model.train_window,
        "validation_window": model.validation_window,
        "refit_on": "all history leads",
        "intercept": round(float(model.model.intercept_[0]), 6),
        "coefficients": model.coefficients(),
        "feature_means": dict(zip(model.design.columns, model.design.means.round(6).tolist(),
                                  strict=True)),
        "feature_stds": dict(zip(model.design.columns, model.design.stds.round(6).tolist(),
                                 strict=True)),
        "validation": model.validation,
    }  # fmt: skip
    (directory / f"{MODEL_VERSION}.json").write_text(
        json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def run() -> StepResult:
    started = time.perf_counter()
    with duckdb.connect(str(config.warehouse_path())) as con:
        frame = feature_mart.load(con)
        model = train(frame)
        scores = score(model, frame)
        _write_tables(con, model, scores)
    _write_artifact(model)

    v = model.validation
    launch = int((scores["cohort"] == "launch").sum())
    detail = (
        f"logistic v1 · validation ({model.validation_window[0][:7]}–"
        f"{model.validation_window[1][:7]}) AUC {v['logistic']['roc_auc']:.3f} "
        f"(challenger {v['gradient_boosting']['roc_auc']:.3f} · rule {v['rule']['roc_auc']:.3f}) · "
        f"Brier {v['logistic']['brier']:.4f} vs {v['logistic']['brier_base_rate']:.4f} base · "
        f"top-decile lift {v['logistic']['top_decile_lift']:.1f}× · {launch:,} launch leads scored "
        f"· {time.perf_counter() - started:.0f}s → ml.lead_scores"
    )
    return StepResult("ok", detail)
