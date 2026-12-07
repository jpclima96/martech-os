"""Ground truth of the simulated world, written to its own DuckDB file (never the warehouse).

Readers: the simulator's response phase and the L5 evaluation only (tests/test_architecture.py).
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from martech_os.simulator.params import SimConfig
from martech_os.simulator.sources import DAY, WebWorld
from martech_os.simulator.traps import Ledger
from martech_os.simulator.world import CHANNELS, COMPANY_SIZES, FORMS, ROLES, Leads


def _ts(seconds: np.ndarray) -> pd.Series:
    return pd.to_datetime(seconds, unit="s", utc=True)


def write_truth(
    path: Path,
    cfg: SimConfig,
    leads: Leads,
    lead_ids: list[tuple[str, int, bool]],
    web: WebWorld,
    accounts: list[tuple[str, int]],
    ledger: Ledger,
    potential_subscriptions: list[dict[str, object]] | None = None,
) -> dict[str, float]:
    primary = {person: lead_id for lead_id, person, is_primary in lead_ids if is_primary}
    consent = pd.array([{1: True, 0: False, -1: None}[int(v)] for v in leads.marketing_consent])
    outcomes = pd.DataFrame(
        {
            "person_id": np.arange(leads.n),
            "primary_lead_id": [primary[i] for i in range(leads.n)],
            "cohort": np.where(leads.launch, "launch", "history"),
            "lead_created_at": _ts(leads.created),
            "decision_at": _ts(leads.created + cfg.decision_day * DAY),
            "channel": [CHANNELS[c].key for c in leads.channel],
            "company_size": [COMPANY_SIZES[s] for s in leads.size],
            "role": [ROLES[r] for r in leads.role],
            "form_id": [FORMS[f] for f in leads.form],
            "analytics_consent": leads.analytics_consent,
            "marketing_consent": consent,
            "z": leads.z,
            "p0": leads.p0,
            "tau": leads.tau,
            "p1": leads.p1,
            "u": leads.u,
            "y0": leads.y0,
            "y1": leads.y1,
            "conversion_day": leads.conversion_day,
            "esp_email": [email.strip().lower() for email in leads.email],
        }
    )
    identity = pd.DataFrame(
        [
            ("crm_lead_id", lead_id, person, "primary_lead" if primary else "repeat_lead")
            for lead_id, person, primary in lead_ids
        ]
        + [("ga4_client_id", cid, person, kind) for cid, person, kind in web.cookies]
        + [("billing_account_id", acc, person, "account") for acc, person in accounts],
        columns=["record_type", "record_id", "person_id", "detail"],
    )
    # Who is behind every person id: leads, visitors who never convert, and bots.
    kinds = {i: "lead" for i in range(leads.n)}
    kinds.update({person: kind for _, person, kind in web.cookies if kind in {"anonymous", "bot"}})
    persons = pd.DataFrame(sorted(kinds.items()), columns=["person_id", "kind"])
    ledger_df = pd.DataFrame(ledger.rows())

    launch = leads.launch
    eligible = launch & (leads.marketing_consent == 1)
    summary = {
        "leads": float(leads.n),
        "launch_leads": float(launch.sum()),
        "eligible_launch_leads": float(eligible.sum()),
        "history_conversion_rate": float(leads.y0[~launch].mean()),
        "launch_baseline_rate_eligible": float(leads.y0[eligible].mean()),
        "expected_ate_eligible": float(leads.tau[eligible].mean()),
        "sample_ate_eligible": float(
            (leads.y1.astype(int) - leads.y0.astype(int))[eligible].mean()
        ),
    }
    summary_df = pd.DataFrame({"metric": list(summary), "value": list(summary.values())})
    config_df = pd.DataFrame({"config_json": [json.dumps(cfg.to_dict(), sort_keys=True)]})

    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as con:
        for name, frame in {
            "world_config": config_df,
            "lead_outcomes": outcomes,
            "identity_map": identity,
            "persons": persons,
            "launch_subscriptions": pd.DataFrame(
                potential_subscriptions or [],
                columns=[
                    "person_id",
                    "subscription_at",
                    "billing_email",
                    "company_domain",
                    "plan",
                    "mrr_brl",
                ],
            ),  # fmt: skip
            "trap_ledger": ledger_df,
            "summary": summary_df,
        }.items():
            con.register("frame", frame)
            con.execute(f"create table {name} as select * from frame")
            con.unregister("frame")
    return summary
