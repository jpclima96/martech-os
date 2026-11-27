"""L0 — Simulated world. See README.md in this folder and docs/simulator.md.

`run()` generates phase 1 of the closed loop: the full history period and the launch cohort up to
its decision moment. It writes source exports to the landing zone and the ground truth to its own
file. It never touches the warehouse.
"""

from __future__ import annotations

import shutil
import time
from collections import Counter

import numpy as np
import yaml

from martech_os import config
from martech_os.collection.plan import default_plan
from martech_os.result import StepResult
from martech_os.simulator.fake import IdentityFactory
from martech_os.simulator.landing import Landing
from martech_os.simulator.params import SimConfig, make_config
from martech_os.simulator.sources import (
    EventFactory,
    Tagger,
    WebGenerator,
    ads_rows,
    billing_events,
    crm_events,
    email_events,
)
from martech_os.simulator.traps import Ledger, plan_traps
from martech_os.simulator.truth import write_truth
from martech_os.simulator.world import build_leads

STREAMS = ("world", "identity", "web", "tags", "ids", "crm", "email", "billing", "ads", "traps")


def _world_ledger(ledger: Ledger, leads, web, accounts) -> None:
    """Record the traps that live in the data itself (not in single malformed records)."""
    counts = web.world.counts
    ledger.add(
        "crm",
        "identity",
        "second form submission -> second lead record",
        counts["second_submissions"],
    )
    ledger.add(
        "ga4", "identity", "second device -> second client id", counts["second_cookie_persons"]
    )
    ledger.add("ga4", "bot", "bot sessions", counts["bot_sessions"])
    ledger.add("ga4", "bot", "bot rows", counts["bot_rows"])
    ledger.add(
        "ga4", "consent", "leads without analytics consent", int((~leads.analytics_consent).sum())
    )
    ledger.add(
        "crm", "consent", "marketing consent refused", int((leads.marketing_consent == 0).sum())
    )
    ledger.add(
        "crm",
        "consent",
        "marketing consent not recorded",
        int((leads.marketing_consent == -1).sum()),
    )
    kinds = Counter(int(leads.billing_kind[int(person)]) for _, person in accounts)
    ledger.add("billing", "identity", "billing email = finance mailbox", kinds[1])
    ledger.add("billing", "identity", "billing email = personal address", kinds[2])

    def utm(source: str, tags) -> None:
        for tag in tags:
            for field, status in (
                ("utm_source", tag.source_status),
                ("utm_medium", tag.medium_status),
            ):
                if status != "canonical":
                    ledger.add(source, "utm", f"{field}:{status}", 1)

    utm("ga4", (hit.tag for hit in web.world.hits if hit.tag is not None))
    utm("crm", (lead.tag for lead in web.world.leads if lead.tag is not None))


def generate(cfg: SimConfig) -> dict[str, object]:
    rngs = dict(
        zip(
            STREAMS,
            (
                np.random.default_rng(s)
                for s in np.random.SeedSequence(cfg.seed).spawn(len(STREAMS))
            ),
            strict=True,
        )
    )
    plan = default_plan()
    with (config.tracking_dir() / "utm_vocabulary.yaml").open(encoding="utf-8") as handle:
        vocabulary = yaml.safe_load(handle)

    leads = build_leads(cfg, rngs["world"], IdentityFactory(rngs["identity"]))
    web = WebGenerator(cfg, rngs["web"], Tagger(cfg, rngs["tags"], vocabulary))
    web.lead_journeys(leads)
    n_anonymous = web.anonymous_visitors(leads.n, person_offset=leads.n)
    web.bots(leads.n, person_offset=leads.n + n_anonymous)

    factory = EventFactory(rngs["ids"])
    crm, lead_ids = crm_events(cfg, rngs["crm"], leads, web.world, factory)
    email = email_events(cfg, rngs["email"], leads, factory)
    billing, accounts = billing_events(cfg, rngs["billing"], leads, factory)
    ads = ads_rows(cfg, rngs["ads"], web.world)

    ledger = Ledger()
    hits = web.world.hits
    traps_rng = rngs["traps"]
    ga4_plan = plan_traps(cfg, traps_rng, "ga4", [h.name for h in hits],
                          np.array([h.tag is None for h in hits]), ledger,
                          late_rate=cfg.late_rate_ga4)  # fmt: skip
    plans = {
        "crm": plan_traps(
            cfg,
            traps_rng,
            "crm",
            [e.event for e in crm],
            np.array([e.clean for e in crm]),
            ledger,
            duplicate_rate=cfg.duplicate_delivery_rate,
        ),  # fmt: skip
        "email": plan_traps(
            cfg,
            traps_rng,
            "email",
            [e.event for e in email],
            np.ones(len(email), bool),
            ledger,
            duplicate_rate=cfg.duplicate_delivery_rate,
            late_rate=cfg.late_rate_email,
        ),  # fmt: skip
        "billing": plan_traps(
            cfg,
            traps_rng,
            "billing",
            [e.event for e in billing],
            np.ones(len(billing), bool),
            ledger,
        ),  # fmt: skip
    }
    ads_plan = plan_traps(
        cfg, traps_rng, "ads", ["daily_spend"] * len(ads), np.ones(len(ads), bool), ledger
    )
    _world_ledger(ledger, leads, web, accounts)

    landing_root = config.landing_dir()
    shutil.rmtree(landing_root, ignore_errors=True)
    landing = Landing(landing_root, cfg)
    landing.ga4(hits, ga4_plan)
    for source, events in (("crm", crm), ("email", email), ("billing", billing)):
        refs = {name: spec.schema_ref for name, spec in plan.for_source(source).items()}
        landing.events(source, events, plans[source], refs)
    landing.ads(ads, ads_plan)
    landing.write_manifest({"seed": cfg.seed, "scale": cfg.scale, "config": cfg.to_dict()})

    truth_path = config.truth_path()
    truth_path.parent.mkdir(parents=True, exist_ok=True)
    summary = write_truth(truth_path, cfg, leads, lead_ids, web.world, accounts, ledger)
    written = sum(
        int(meta["rows"]) for meta in landing.files.values()
    )  # incl. duplicate deliveries
    return {"summary": summary, "rows": written, "files": len(landing.files), "ledger": ledger}


def run(scale: str | None = None, seed: int | None = None) -> StepResult:
    cfg = make_config(scale, seed)
    started = time.perf_counter()
    out = generate(cfg)
    summary = out["summary"]
    malformed = sum(out["ledger"].malformed().values())
    detail = (
        f"scale={cfg.scale} seed={cfg.seed}: {int(summary['leads']):,} leads "
        f"({int(summary['launch_leads']):,} in the launch cohort) · {out['rows']:,} records "
        f"in {out['files']} files · {malformed:,} malformed planted · "
        f"{time.perf_counter() - started:.0f}s → data/landing (truth → data/truth.duckdb)"
    )
    return StepResult("ok", detail)
