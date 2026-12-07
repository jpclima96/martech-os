"""Every number that shapes the simulated world lives here, next to its rationale.

Scales change only the volume (leads per month); behaviour and trap *rates* are identical, so a
`tiny` run in the test suite exercises exactly the same code paths as the `full` demo.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from datetime import date

SCALES: dict[str, int] = {"full": 5_000, "small": 600, "tiny": 60}  # leads per month
DEFAULT_SCALE = "full"
DEFAULT_SEED = 42


@dataclass(frozen=True)
class SimConfig:
    seed: int = DEFAULT_SEED
    scale: str = DEFAULT_SCALE
    leads_per_month: int = SCALES[DEFAULT_SCALE]

    # --- calendar ---------------------------------------------------------------------------
    start: date = date(2025, 1, 1)
    months: int = 12
    history_months: int = 9  # months 1-9: business as usual, outcomes observed (training data)
    decision_day: int = 7  # launch leads are scored + assigned 7 days after becoming a lead
    outcome_window_days: int = 60  # conversion target: paid subscription within 60 days
    utc_offset_hours: int = -3  # GA4 property timezone America/Sao_Paulo (no DST since 2019)

    # --- traffic ----------------------------------------------------------------------------
    anon_visitors_per_lead: float = 0.8  # visitors who never become leads
    bot_sessions_per_lead: float = 0.06

    # --- planted causal model (see docs/simulator.md) --------------------------------------
    base_logit: float = -3.6  # with intent_slope 1.5 -> ~7% baseline conversion
    intent_slope: float = 1.5
    tau_max: float = 0.05  # peak uplift of the AI nurture, in probability points
    tau_peak: float = 0.3  # intent where nurture helps most (the persuadable middle)
    tau_width: float = 0.7  # -> uplift ~0 for high-intent leads who buy anyway

    # --- consent ----------------------------------------------------------------------------
    analytics_consent: float = 0.80  # GA4 cookie banner accepted
    marketing_consent_yes: float = 0.85  # form checkbox ticked
    marketing_consent_no: float = 0.07  # explicit refusal; the remainder is "not recorded"

    # --- identity traps ---------------------------------------------------------------------
    second_submission_rate: float = 0.06  # same person fills a form again -> 2nd CRM lead
    second_cookie_rate: float = 0.15  # same person on a second device -> 2nd GA4 client id
    billing_finance_email: float = 0.15  # billing email = financeiro@<company domain>
    billing_personal_email: float = 0.10  # billing email = a personal address

    # --- tagging traps ----------------------------------------------------------------------
    utm_variant_rate: float = 0.25  # "Facebook", "fb", "Paid Social"... (mappable)
    utm_unknown_rate: float = 0.03  # typos nobody planned for ("facebok")
    utm_stripped_rate: float = 0.08  # paid click whose UTMs were lost

    # --- delivery traps ---------------------------------------------------------------------
    duplicate_delivery_rate: float = 0.01  # webhook delivered twice (same event_id)
    late_rate_ga4: float = 0.02  # row lands in a later daily export
    late_rate_email: float = 0.03  # webhook retried days later
    malformed_rate: float = 0.002  # per malformation class, per source
    min_trap_count: int = 2  # every trap class is planted at least this often, even in `tiny`

    @property
    def n_leads(self) -> int:
        return self.leads_per_month * self.months

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["start"] = self.start.isoformat()
        return data


def config_from_dict(data: dict[str, object]) -> SimConfig:
    """Rebuild the config phase 1 stored with the truth (the response phase reuses it)."""
    values = dict(data)
    values["start"] = date.fromisoformat(str(values["start"]))
    return SimConfig(**values)


def make_config(scale: str | None = None, seed: int | None = None) -> SimConfig:
    """Build a config from explicit arguments, falling back to MOS_SCALE / MOS_SEED."""
    scale = scale or os.environ.get("MOS_SCALE") or DEFAULT_SCALE
    if scale not in SCALES:
        raise ValueError(f"unknown scale {scale!r}; choose one of {sorted(SCALES)}")
    if seed is None:
        seed = int(os.environ.get("MOS_SEED", DEFAULT_SEED))
    return SimConfig(seed=seed, scale=scale, leads_per_month=SCALES[scale])
