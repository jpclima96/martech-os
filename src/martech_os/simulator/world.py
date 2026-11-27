"""The population of the simulated business and the causal model planted in it.

Each lead is a person with a latent purchase intent `z`. Intent drives everything observable
(pages viewed, pricing visits, form type, email engagement) *and* the baseline probability of
buying. AI nurture adds an uplift `tau(z)` that peaks for mid-intent leads and vanishes for leads
who would buy anyway — so "high propensity" and "high uplift" are different people, by design.

Potential outcomes share one uniform draw per lead (common random numbers):
    Y0 = U < p0          (outcome without AI nurture)
    Y1 = U < p0 + tau    (outcome with AI nurture)
so the true effect on any sample is known exactly, and treatment never hurts a lead.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import numpy as np
from scipy.special import expit

from martech_os.simulator.fake import IdentityFactory
from martech_os.simulator.params import SimConfig


@dataclass(frozen=True)
class Channel:
    key: str
    share: float  # share of leads acquired through this channel
    intent_shift: float  # mean intent of leads it brings (search > social)
    source: str | None  # canonical utm_source when the channel is tagged
    medium: str | None
    referrer: str | None
    campaigns: tuple[str, ...] = ()
    first_touch: tuple[str, str, str] = ("(direct)", "(none)", "(direct)")  # name, medium, source

    @property
    def paid(self) -> bool:
        return bool(self.campaigns)


CHANNELS: tuple[Channel, ...] = (
    Channel("meta", 0.30, -0.3, "meta", "paid_social", "https://l.facebook.com/",
            ("cf_meta_prospecting_ebook", "cf_meta_retargeting", "cf_meta_lookalike_trial")),
    Channel("google_ads", 0.25, 0.3, "google", "cpc", "https://www.google.com/",
            ("cf_google_search_brand", "cf_google_search_generic", "cf_google_pmax")),
    Channel("linkedin", 0.10, 0.1, "linkedin", "paid_social", "https://www.linkedin.com/",
            ("cf_linkedin_cfo_leadgen", "cf_linkedin_retargeting")),
    Channel("organic_search", 0.20, 0.1, None, None, "https://www.google.com/",
            first_touch=("(organic)", "organic", "google")),
    Channel("referral", 0.08, 0.2, None, None, "https://www.contabeis.example/",
            first_touch=("(referral)", "referral", "contabeis.example")),
    Channel("direct", 0.07, 0.0, None, None, None),
)  # fmt: skip
ANON_CHANNEL_SHARE = np.array([0.22, 0.12, 0.04, 0.34, 0.10, 0.18])  # visitors who never convert

COMPANY_SIZES = ("1-9", "10-49", "50-249", "250+")
SIZE_SHARE = np.array([0.45, 0.35, 0.15, 0.05])
SIZE_EFFECT = np.array([-0.2, 0.15, 0.25, -0.4])  # SMB product: very large firms buy less

ROLES = ("owner", "finance", "accounting", "operations", "other")
ROLE_SHARE = np.array([0.35, 0.25, 0.15, 0.15, 0.10])
ROLE_EFFECT = np.array([0.2, 0.3, 0.0, -0.2, -0.5])

FORMS = ("ebook", "newsletter", "demo_request", "free_trial")
FORM_BASE = np.array([0.6, 0.1, -1.0, -0.7])
FORM_SLOPE = np.array([-0.4, -0.6, 0.7, 0.8])  # high intent -> demo / trial forms

BILLING_KINDS = ("same", "finance", "personal")


@dataclass
class Leads:
    """One entry per person who becomes a lead. Columnar: numpy arrays + string lists."""

    n: int
    created: np.ndarray  # unix seconds, UTC
    month: np.ndarray
    launch: np.ndarray  # bool — created in the launch period
    channel: np.ndarray  # index into CHANNELS
    size: np.ndarray
    role: np.ndarray
    form: np.ndarray
    z: np.ndarray
    p0: np.ndarray
    tau: np.ndarray
    p1: np.ndarray
    u: np.ndarray
    y0: np.ndarray
    y1: np.ndarray
    conversion_day: np.ndarray
    analytics_consent: np.ndarray  # bool
    marketing_consent: np.ndarray  # 1 yes / 0 no / -1 not recorded
    second_cookie: np.ndarray  # bool
    second_submission: np.ndarray  # bool
    second_delay_days: np.ndarray
    billing_kind: np.ndarray  # index into BILLING_KINDS
    first_name: list[str] = field(default_factory=list)
    last_name: list[str] = field(default_factory=list)
    company: list[str] = field(default_factory=list)
    domain: list[str] = field(default_factory=list)
    email: list[str] = field(default_factory=list)
    phone: list[str | None] = field(default_factory=list)
    second_email: list[str | None] = field(default_factory=list)
    billing_email: list[str] = field(default_factory=list)


def epoch(cfg: SimConfig) -> float:
    """Unix seconds of the first local midnight of the simulation."""
    local_midnight = datetime(cfg.start.year, cfg.start.month, cfg.start.day, tzinfo=UTC)
    return (local_midnight - timedelta(hours=cfg.utc_offset_hours)).timestamp()


def month_starts(cfg: SimConfig) -> np.ndarray:
    """Unix seconds (UTC) of each local month start, plus the end of the last month."""
    starts = []
    year, month = cfg.start.year, cfg.start.month
    for _ in range(cfg.months + 1):
        moment = datetime(year, month, 1, tzinfo=UTC) - timedelta(hours=cfg.utc_offset_hours)
        starts.append(moment.timestamp())
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return np.array(starts)


def business_hour(rng: np.random.Generator, n: int) -> np.ndarray:
    """Seconds after local midnight, weighted to Brazilian office hours."""
    weights = np.array(
        [1, 1, 1, 1, 1, 2, 4, 7, 10, 12, 12, 11, 9, 11, 12, 12, 11, 9, 7, 6, 5, 4, 3, 2], float
    )
    hours = rng.choice(24, size=n, p=weights / weights.sum())
    return hours * 3600 + rng.integers(0, 3600, size=n)


def tau_of(z: np.ndarray, cfg: SimConfig) -> np.ndarray:
    return cfg.tau_max * np.exp(-((z - cfg.tau_peak) ** 2) / (2 * cfg.tau_width**2))


def build_leads(cfg: SimConfig, rng: np.random.Generator, ids: IdentityFactory) -> Leads:
    n = cfg.n_leads
    starts = month_starts(cfg)
    month = np.repeat(np.arange(cfg.months), cfg.leads_per_month)
    days_in_month = ((starts[1:] - starts[:-1]) / 86_400).astype(int)
    day = (rng.random(n) * days_in_month[month]).astype(int)
    created = starts[month] + day * 86_400 + business_hour(rng, n) + rng.random(n)  # sub-second
    order = np.argsort(created, kind="stable")  # leads numbered in creation order
    created, month = created[order], month[order]

    channel = rng.choice(len(CHANNELS), size=n, p=[c.share for c in CHANNELS])
    shift = np.array([c.intent_shift for c in CHANNELS])[channel]
    z = rng.normal(shift, 1.0)
    size = rng.choice(len(COMPANY_SIZES), size=n, p=SIZE_SHARE)
    role = rng.choice(len(ROLES), size=n, p=ROLE_SHARE)
    form_logits = FORM_BASE + np.outer(z, FORM_SLOPE)
    form_p = np.exp(form_logits) / np.exp(form_logits).sum(axis=1, keepdims=True)
    form = (rng.random(n)[:, None] > np.cumsum(form_p, axis=1)).sum(axis=1)

    p0 = expit(cfg.base_logit + cfg.intent_slope * z + SIZE_EFFECT[size] + ROLE_EFFECT[role])
    tau = tau_of(z, cfg)
    p1 = np.minimum(p0 + tau, 0.99)
    u = rng.random(n)
    y0, y1 = u < p0, u < p1
    # Conversion requires a trial of at least `decision_day` days, so it always happens after
    # the launch decision — no lead converts before the stack has a chance to act.
    gamma = np.floor(rng.gamma(2.0, 9.0, size=n)).astype(int)
    conversion_day = np.clip(
        cfg.decision_day + 1 + gamma, cfg.decision_day + 1, cfg.outcome_window_days
    )

    consent_p = [cfg.marketing_consent_yes, cfg.marketing_consent_no]
    consent_p.append(1 - sum(consent_p))
    marketing = np.array([1, 0, -1])[rng.choice(3, size=n, p=consent_p)]
    launch = month >= cfg.history_months
    second_submission = rng.random(n) < cfg.second_submission_rate
    second_delay = rng.uniform(1, 30, size=n)
    # A launch lead's re-submission after the decision belongs to the response phase.
    second_submission &= ~(launch & (second_delay >= cfg.decision_day))
    billing_p = [1 - cfg.billing_finance_email - cfg.billing_personal_email]
    billing_p += [cfg.billing_finance_email, cfg.billing_personal_email]

    leads = Leads(
        n=n,
        created=created,
        month=month,
        launch=launch,
        channel=channel,
        size=size,
        role=role,
        form=form,
        z=z,
        p0=p0,
        tau=tau,
        p1=p1,
        u=u,
        y0=y0,
        y1=y1,
        conversion_day=conversion_day,
        analytics_consent=rng.random(n) < cfg.analytics_consent,
        marketing_consent=marketing,
        second_cookie=rng.random(n) < cfg.second_cookie_rate,
        second_submission=second_submission,
        second_delay_days=second_delay,
        billing_kind=rng.choice(3, size=n, p=billing_p),
    )
    has_phone = rng.random(n) < 0.6
    for i in range(n):
        first, last = ids.person()
        company, domain = ids.company()
        email = ids.work_email(first, last, domain)
        leads.first_name.append(first)
        leads.last_name.append(last)
        leads.company.append(company)
        leads.domain.append(domain)
        leads.email.append(email)
        leads.phone.append(ids.phone() if has_phone[i] else None)
        leads.second_email.append(ids.email_variant(email) if second_submission[i] else None)
        kind = BILLING_KINDS[leads.billing_kind[i]]
        if kind == "finance":
            leads.billing_email.append(ids.finance_email(domain))
        elif kind == "personal":
            leads.billing_email.append(ids.personal_email(first, last))
        else:
            leads.billing_email.append(email)
    return leads
