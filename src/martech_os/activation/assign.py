"""Randomise eligible launch leads into AI nurture (treatment) or holdout: stratified, auditable.

Within each score decile, eligible leads are ordered by sha256(salt:lead_id) and the first
`holdout_share` of them (rounded) go to the holdout. The result is:
- random with respect to everything about the lead (a hash of an id the lead never chose);
- exactly balanced by score decile, so the effect can be estimated decile by decile (L5);
- reproducible by anyone with the salt — an auditor can recompute every assignment.

Leads without marketing consent (or unsubscribed before the decision) are never randomised: they
are recorded as `not_eligible` and get the standard path.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import duckdb
import pandas as pd
import yaml

RULES_PATH = Path(__file__).with_name("rules.yaml")
ARMS = ("treatment", "holdout", "not_eligible")


@cache
def rules() -> dict:
    with RULES_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@dataclass(frozen=True)
class Experiment:
    name: str
    holdout_share: float
    salt: str

    @classmethod
    def from_rules(cls) -> Experiment:
        spec = rules()["experiment"]
        return cls(spec["name"], float(spec["holdout_share"]), str(spec["salt"]))


def hash_key(salt: str, lead_id: str) -> str:
    return hashlib.sha256(f"{salt}:{lead_id}".encode()).hexdigest()


def candidates(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Every launch lead, with its decision-time score and eligibility."""
    return con.execute("""
        select
            l.lead_id, l.person_id, l.decision_at, l.is_eligible_for_nurture,
            s.score, s.decile, s.model_version
        from marts.fct_leads as l
        join ml.lead_scores as s on s.lead_id = l.lead_id
        where l.cohort = 'launch'
        order by l.lead_id""").df()


def assign(frame: pd.DataFrame, experiment: Experiment) -> pd.DataFrame:
    out = frame.copy()
    out["stratum"] = "decile_" + out["decile"].astype(int).astype(str).str.zfill(2)
    out["assignment_key"] = [hash_key(experiment.salt, lead) for lead in out["lead_id"]]
    out["arm"] = "not_eligible"
    eligible = out[out["is_eligible_for_nurture"].astype(bool)]
    for _, group in eligible.groupby("stratum"):
        ordered = group.sort_values("assignment_key")
        n_holdout = round(experiment.holdout_share * len(ordered))
        out.loc[ordered.index[:n_holdout], "arm"] = "holdout"
        out.loc[ordered.index[n_holdout:], "arm"] = "treatment"
    out["experiment"] = experiment.name
    out["assigned_at"] = out["decision_at"]
    columns = ["lead_id", "person_id", "experiment", "arm", "stratum", "score", "decile",
               "model_version", "assigned_at", "assignment_key"]  # fmt: skip
    return out[columns].sort_values("lead_id").reset_index(drop=True)
