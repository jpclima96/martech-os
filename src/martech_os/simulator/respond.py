"""Phase 2 of the closed loop: the world reacts to what the stack actually did.

Phase 1 (`mos simulate`) published the history period in full and, for the launch cohort, only what
happened up to each lead's decision moment; everything after it was generated too, but deferred
(kept beside the truth, unpublished). Then the stack scored the launch leads (L3) and the activation
layer randomised them and synced the treatment arm into the email tool's `ai_nurture` list (L4).

`respond()` reads that list **from the destination ESP** — the world reacts to what reached the
tool, not to what the stack intended — and publishes, as a later delivery into the landing zone:

1. the deferred activity (sessions, newsletter, demos, trials after the decision moment);
2. the AI nurture sequence, only to leads on the list (opens and clicks driven by latent intent);
3. the subscriptions: a lead on the list converts if Y1, every other launch lead if Y0 — the
   potential outcomes planted in phase 1. The effect L5 must find is therefore the planted one,
   realised on exactly the leads the stack treated.

It is idempotent: a second run replaces the files of the first.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import numpy as np
import orjson
import pandas as pd
from scipy.special import expit

from martech_os import config
from martech_os.collection.plan import default_plan
from martech_os.result import StepResult
from martech_os.simulator.landing import Landing
from martech_os.simulator.params import SimConfig, config_from_dict
from martech_os.simulator.sources import DAY, PRICING_PATH, SITE, Event, EventFactory
from martech_os.simulator.traps import TrapPlan

NURTURE_LIST = "ai_nurture"
NURTURE_DAYS = (0.5, 3.0, 7.0, 14.0, 21.0)  # days after the decision moment
RESPONSE_TAG = "response"  # deferred activity (same file names phase 2 always uses)
OUTCOME_TAG = "outcome"  # what the stack's decision caused: nurture emails and subscriptions
MANIFEST = "_response_manifest.json"


def _deferred_dir() -> Path:
    return config.truth_path().parent / "truth_deferred"


def _truth(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(config.truth_path()), read_only=True) as con:
        return con.execute(sql).df()


def treated_lead_ids(destinations: Path | None = None) -> set[str]:
    """Lead ids on the ESP's AI nurture list — what actually reached the tool."""
    path = destinations or config.destinations_path()
    if not path.exists():
        return set()
    with duckdb.connect(str(path), read_only=True) as con:
        exists = con.execute(
            "select count(*) from information_schema.tables "
            "where table_schema = 'esp' and table_name = 'list_members'"
        ).fetchall()[0][0]
        if not exists:
            return set()
        rows = con.execute(
            "select lead_id from esp.list_members where list_name = ?", [NURTURE_LIST]
        ).fetchall()
    return {lead_id for (lead_id,) in rows}


def _clear_previous(landing: Path) -> None:
    manifest = landing / MANIFEST
    if not manifest.exists():
        return
    for rel in json.loads(manifest.read_text())["files"]:
        (landing / rel).unlink(missing_ok=True)
    manifest.unlink()


def _nurture_emails(cfg: SimConfig, launch: pd.DataFrame, factory: EventFactory,
                    rng: np.random.Generator) -> list[Event]:  # fmt: skip
    out: list[Event] = []
    seq = 0
    for row in launch[launch["treated"]].itertuples():
        s = float(expit(row.z))
        decision = row.decision_ts
        horizon = row.created_ts + cfg.outcome_window_days * DAY
        for step, offset in enumerate(NURTURE_DAYS, start=1):
            sent_at = decision + offset * DAY
            seq += 1
            base = {"message_id": f"n-{seq:08d}", "campaign_id": f"ai_nurture_{step}",
                    "list": "nurture", "email": row.esp_email}  # fmt: skip
            out.append(
                factory.make("email_sent", "email", sent_at, dict(base), person=row.person_id)
            )
            if rng.random() < 0.20 + 0.50 * s:
                opened = sent_at + float(rng.exponential(6 * 3600))
                if opened <= horizon:
                    out.append(factory.make("email_opened", "email", opened, dict(base),
                                            person=row.person_id))  # fmt: skip
                    if rng.random() < 0.10 + 0.35 * s:
                        clicked = opened + float(rng.exponential(600))
                        url = f"{SITE}{PRICING_PATH if rng.random() < 0.3 + 0.5 * s else '/demo'}"
                        if clicked <= horizon:
                            out.append(factory.make("email_clicked", "email", clicked,
                                                    {**base, "url": url},
                                                    person=row.person_id))  # fmt: skip
            if rng.random() < 0.006:
                unsubscribed = sent_at + float(rng.uniform(60, 3600))
                out.append(factory.make("email_unsubscribed", "email", unsubscribed, dict(base),
                                        person=row.person_id))  # fmt: skip
                break
    return out


def _subscriptions(launch: pd.DataFrame, potential: pd.DataFrame, first_account: int,
                   factory: EventFactory) -> tuple[list[Event], list[tuple[str, int]]]:  # fmt: skip
    converting = set(launch.loc[launch["y_realised"], "person_id"].astype(int))
    rows = potential[potential["person_id"].isin(converting)]
    rows = rows.sort_values(["subscription_at", "person_id"])
    events, accounts = [], []
    for k, row in enumerate(rows.itertuples(), start=first_account):
        account_id = f"A{k:07d}"
        props = {
            "subscription_id": f"S{k:07d}",
            "account_id": account_id,
            "billing_email": row.billing_email,
            "company_domain": row.company_domain,
            "plan": row.plan,
            "mrr_brl": float(row.mrr_brl),
            "currency": "BRL",
        }
        events.append(factory.make("subscription_started", "billing", float(row.subscription_at),
                                   props, person=int(row.person_id)))  # fmt: skip
        accounts.append((account_id, int(row.person_id)))
    return events, accounts


def respond(destinations: Path | None = None) -> dict[str, int]:
    landing = config.landing_dir()
    deferred = _deferred_dir()
    if not (landing / "_manifest.json").exists() or not deferred.exists():
        raise FileNotFoundError("no phase-1 world: run `mos simulate` first")
    cfg = config_from_dict(json.loads(_truth("select config_json from world_config").iat[0, 0]))

    treated_leads = treated_lead_ids(destinations)
    launch = _truth("""
        select o.person_id, o.primary_lead_id, o.z, o.y0, o.y1, o.esp_email,
               epoch(o.lead_created_at) as created_ts, epoch(o.decision_at) as decision_ts
        from lead_outcomes as o where o.cohort = 'launch' order by o.person_id""")
    lead_person = _truth("""
        select record_id as lead_id, person_id from identity_map
        where record_type = 'crm_lead_id'""")
    treated_people = set(lead_person.loc[lead_person["lead_id"].isin(treated_leads), "person_id"])
    launch["treated"] = launch["person_id"].isin(treated_people)
    launch["y_realised"] = np.where(launch["treated"], launch["y1"], launch["y0"]).astype(bool)

    _clear_previous(landing)
    files: dict[str, dict[str, object]] = {}
    for path in sorted(p for p in deferred.rglob("*.jsonl.gz")):
        rel = path.relative_to(deferred)
        (landing / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, landing / rel)
    deferred_manifest = json.loads((deferred / f"_{RESPONSE_TAG}_manifest.json").read_text())
    files.update(deferred_manifest["files"])

    rng = np.random.default_rng(np.random.SeedSequence([cfg.seed, 2]))
    factory = EventFactory(rng)
    emails = _nurture_emails(cfg, launch, factory, rng)
    history_accounts = int(
        _truth("""
        select count(*) from identity_map
        where record_type = 'billing_account_id' and detail = 'account'""").iat[0, 0]
    )
    potential = _truth("select * from launch_subscriptions")
    billing, accounts = _subscriptions(launch, potential, history_accounts + 1, factory)

    plan = default_plan()
    outcome = Landing(landing, cfg, tag=OUTCOME_TAG)
    for source, events in (("email", emails), ("billing", billing)):
        refs = {name: spec.schema_ref for name, spec in plan.for_source(source).items()}
        outcome.events(source, events, TrapPlan(), refs)
    files.update(outcome.files)
    summary = {
        "launch_leads": int(len(launch)),
        "treated": int(launch["treated"].sum()),
        "subscriptions": len(billing),
        "nurture_emails": sum(e.event == "email_sent" for e in emails),
        "rows": sum(int(meta["rows"]) for meta in files.values()),
        "files": len(files),
    }
    manifest = {
        "phase": "response",
        "seed": cfg.seed,
        **summary,
        "files": dict(sorted(files.items())),
    }
    (landing / MANIFEST).write_bytes(orjson.dumps(manifest, option=orjson.OPT_INDENT_2) + b"\n")

    realised = launch[["person_id", "primary_lead_id", "treated", "y_realised"]]
    new_accounts = pd.DataFrame(
        [("billing_account_id", account, person, "launch_account") for account, person in accounts],
        columns=["record_type", "record_id", "person_id", "detail"],
    )
    with duckdb.connect(str(config.truth_path())) as con:
        con.register("realised", realised)
        con.execute("create or replace table realised_assignment as select * from realised")
        con.unregister("realised")
        con.execute("delete from identity_map where detail = 'launch_account'")
        con.register("new_accounts", new_accounts)
        con.execute("insert into identity_map select * from new_accounts")
        con.unregister("new_accounts")
    return summary


def run() -> StepResult:
    summary = respond()
    detail = (
        f"the world responds: {summary['treated']:,} of {summary['launch_leads']:,} launch leads "
        f"found on the ESP's ai_nurture list · {summary['nurture_emails']:,} nurture emails · "
        f"{summary['subscriptions']:,} subscriptions · {summary['rows']:,} records in "
        f"{summary['files']} files → data/landing"
    )
    return StepResult("ok", detail)
