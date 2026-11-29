"""Train, validate and score the lead propensity model.

Validation is temporal: the model is fit on the earlier history months and judged on the later
ones, as it will be used — on leads it has never seen, from a later period. Only then is it refit
on the whole history and used to score the launch cohort at its decision moment.

Production model: a regularised logistic regression (interpretable, calibrated, reason codes from
its coefficients). A gradient-boosting challenger and a one-line business rule are evaluated on
the same split, so the choice is a measured one (ADR 0008).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from martech_os.scoring.features import NOT_REASONS, Design, fit_design, raw_matrix, reason

MODEL_VERSION = "lead_propensity_v1"
C_GRID = (0.01, 0.03, 0.1, 0.3, 1.0)
VALIDATION_MONTHS = 3  # the last 3 history months are held out
CALIBRATION_BINS = 10


def rule_score(frame: pd.DataFrame) -> np.ndarray:
    """The rule a team would use without a model: hand-raisers first."""
    hand_raiser = frame["form_id"].isin(["free_trial", "demo_request"])
    return (hand_raiser | frame["started_trial"] | frame["booked_demo"]).astype(float).to_numpy()


def metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    order = np.argsort(-p, kind="stable")
    top = order[: max(1, len(order) // 10)]
    base = float(y.mean())
    return {
        "rows": float(len(y)),
        "positives": float(y.sum()),
        "base_rate": base,
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, np.clip(p, 0, 1))),
        "brier_base_rate": base * (1 - base),
        "log_loss": float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))),
        "top_decile_lift": float(y[top].mean() / base) if base else float("nan"),
    }


def deciles(p: np.ndarray) -> np.ndarray:
    """1 = the 10% highest scores, 10 = the lowest (ties broken by position, deterministic)."""
    ranks = pd.Series(-p).rank(method="first").to_numpy()
    return np.ceil(ranks / len(p) * 10).astype(int).clip(1, 10)


def calibration(y: np.ndarray, p: np.ndarray) -> pd.DataFrame:
    frame = pd.DataFrame({"y": y, "p": p, "bin": deciles(p)})
    return (
        frame.groupby("bin")
        .agg(rows=("y", "size"), mean_score=("p", "mean"), observed_rate=("y", "mean"))
        .reset_index()
    )


def gains(y: np.ndarray, p: np.ndarray) -> pd.DataFrame:
    frame = pd.DataFrame({"y": y, "decile": deciles(p)})
    table = (
        frame.groupby("decile")
        .agg(rows=("y", "size"), conversions=("y", "sum"), rate=("y", "mean"))
        .reset_index()
    )
    table["lift"] = table["rate"] / y.mean()
    table["cumulative_share_of_conversions"] = table["conversions"].cumsum() / y.sum()
    return table


@dataclass
class TrainedModel:
    design: Design
    model: LogisticRegression
    c: float
    train_window: tuple[str, str]
    validation_window: tuple[str, str]
    validation: dict[str, dict[str, float]] = field(default_factory=dict)
    calibration: pd.DataFrame | None = None
    gains: pd.DataFrame | None = None

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(self.design.transform(frame))[:, 1]

    def coefficients(self) -> dict[str, float]:
        return dict(zip(self.design.columns, self.model.coef_[0].round(6).tolist(), strict=True))

    def reasons(self, frame: pd.DataFrame, k: int = 3) -> list[list[str]]:
        """Top-k reasons a lead scores above average: features where the lead sits *above* the
        average lead and the coefficient is positive (features are standardised, so the
        contribution is coefficient × distance from the average). A below-average value never
        becomes a reason — "visited the site 0×" explains nothing to a sales rep."""
        x = self.design.transform(frame)
        explainable = np.array([c not in NOT_REASONS for c in self.design.columns])
        positive = (x > 0) & (self.model.coef_[0] > 0) & explainable
        contributions = np.where(positive, x * self.model.coef_[0], 0)
        top = np.argsort(-contributions, axis=1, kind="stable")[:, :k]
        values = {c: frame[c].to_numpy() for c in frame.columns}
        return [
            [
                reason(self.design.columns[j], {c: v[i] for c, v in values.items()})
                for j in top[i]
                if contributions[i, j] > 0
            ]
            for i in range(len(frame))
        ]


def split(history: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    months = sorted(pd.to_datetime(history["lead_date"]).dt.to_period("M").unique())
    cut = months[-VALIDATION_MONTHS]
    month = pd.to_datetime(history["lead_date"]).dt.to_period("M")
    return month < cut, month >= cut


def _fit_logistic(x: np.ndarray, y: np.ndarray, c: float) -> LogisticRegression:
    return LogisticRegression(C=c, max_iter=5000).fit(x, y)


def train(features: pd.DataFrame) -> TrainedModel:
    history = features[features["cohort"] == "history"].reset_index(drop=True)
    if history.empty or history["label_converted_60d"].isna().all():
        raise ValueError("no labelled history leads to train on")
    y = history["label_converted_60d"].astype(int).to_numpy()
    is_train, is_valid = split(history)
    train_rows, valid_rows = history[is_train], history[is_valid]
    y_train, y_valid = y[is_train.to_numpy()], y[is_valid.to_numpy()]

    design = fit_design(train_rows)
    x_train, x_valid = design.transform(train_rows), design.transform(valid_rows)
    # C chosen on validation log-loss: it rewards calibrated probabilities, not just ranking.
    scored = {c: _fit_logistic(x_train, y_train, c) for c in C_GRID}
    best_c = min(C_GRID, key=lambda c: log_loss(y_valid, scored[c].predict_proba(x_valid)[:, 1]))
    p_valid = scored[best_c].predict_proba(x_valid)[:, 1]

    challenger = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=0)
    challenger.fit(raw_matrix(train_rows), y_train)
    p_challenger = challenger.predict_proba(raw_matrix(valid_rows))[:, 1]

    validation = {
        "logistic": metrics(y_valid, p_valid),
        "gradient_boosting": metrics(y_valid, p_challenger),
        "rule": metrics(y_valid, rule_score(valid_rows)),
    }

    # Refit the chosen model on the whole history: the launch cohort is scored by it.
    final_design = fit_design(history)
    final = _fit_logistic(final_design.transform(history), y, best_c)
    dates = pd.to_datetime(history["lead_date"])
    return TrainedModel(
        design=final_design,
        model=final,
        c=best_c,
        train_window=(str(dates[is_train].min().date()), str(dates[is_train].max().date())),
        validation_window=(str(dates[is_valid].min().date()), str(dates[is_valid].max().date())),
        validation=validation,
        calibration=calibration(y_valid, p_valid),
        gains=gains(y_valid, p_valid),
    )


def score(model: TrainedModel, features: pd.DataFrame) -> pd.DataFrame:
    """Score every lead; deciles are ranked within each cohort."""
    out = features[["person_id", "lead_id", "cohort", "decision_at"]].copy()
    out = out.rename(columns={"decision_at": "scored_at"})
    out["score"] = model.predict(features)
    out["decile"] = 0
    for cohort in out["cohort"].unique():
        mask = (out["cohort"] == cohort).to_numpy()
        out.loc[mask, "decile"] = deciles(out.loc[mask, "score"].to_numpy())
    reasons = model.reasons(features)
    for k in range(3):
        out[f"reason_{k + 1}"] = [r[k] if len(r) > k else None for r in reasons]
    out["model_version"] = MODEL_VERSION
    return out
