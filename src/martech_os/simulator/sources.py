"""Turn the population into what each source system would actually record.

Records are kept compact (slotted objects) and rendered to JSON only when written, so the `full`
scale (~1M GA4 rows) fits comfortably in memory. Every lead's behaviour is generated over the whole
outcome window; what a launch lead does after its decision moment (lead created + decision_day) is
*deferred* by `simulator.generate` and released by the response phase — never drawn differently.
"""

from __future__ import annotations

import zlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urlencode

import numpy as np
from scipy.special import expit

from martech_os.simulator.params import SimConfig
from martech_os.simulator.world import (
    CHANNELS,
    COMPANY_SIZES,
    FORMS,
    ROLES,
    Channel,
    Leads,
    month_starts,
)

DAY = 86_400.0
SITE = "https://www.caixaflow.example"
STREAM_ID = "4823917650"
FORM_PATH = {
    "ebook": "/ebook/guia-do-fluxo-de-caixa",
    "newsletter": "/blog/como-organizar-as-financas",
    "demo_request": "/demo",
    "free_trial": "/teste-gratis",
}
PRICING_PATH = "/precos"
GENERIC_PATHS = (
    "/",
    "/funcionalidades",
    "/integracoes",
    "/clientes",
    "/blog/conciliacao-bancaria",
    "/blog/dre-para-pequenas-empresas",
    "/blog/capital-de-giro",
)
TITLES = {
    "/": "CaixaFlow — gestão financeira para PMEs",
    "/funcionalidades": "Funcionalidades | CaixaFlow",
    "/integracoes": "Integrações | CaixaFlow",
    "/clientes": "Clientes | CaixaFlow",
    "/precos": "Preços | CaixaFlow",
    "/demo": "Agende uma demonstração | CaixaFlow",
    "/teste-gratis": "Teste grátis por 14 dias | CaixaFlow",
    "/ebook/guia-do-fluxo-de-caixa": "E-book: guia do fluxo de caixa | CaixaFlow",
    "/blog/como-organizar-as-financas": "Como organizar as finanças da empresa | Blog CaixaFlow",
    "/blog/conciliacao-bancaria": "Conciliação bancária na prática | Blog CaixaFlow",
    "/blog/dre-para-pequenas-empresas": "DRE para pequenas empresas | Blog CaixaFlow",
    "/blog/capital-de-giro": "Capital de giro sem mistério | Blog CaixaFlow",
}
DEVICES = (
    {"category": "desktop", "operating_system": "Windows", "web_info": {"browser": "Chrome"}},
    {"category": "desktop", "operating_system": "Windows", "web_info": {"browser": "Edge"}},
    {"category": "desktop", "operating_system": "Macintosh", "web_info": {"browser": "Safari"}},
    {"category": "desktop", "operating_system": "Macintosh", "web_info": {"browser": "Chrome"}},
    {"category": "mobile", "operating_system": "Android", "web_info": {"browser": "Chrome"}},
    {"category": "mobile", "operating_system": "iOS", "web_info": {"browser": "Safari"}},
    {"category": "tablet", "operating_system": "iOS", "web_info": {"browser": "Safari"}},
    {"category": "desktop", "operating_system": "Linux", "web_info": {"browser": "HeadlessChrome"}},
)
DESKTOP, MOBILE, BOT_DEVICE = (0, 1, 2, 3), (4, 5, 6), 7
GEOS = (
    {"country": "Brazil", "region": "State of Sao Paulo", "city": "Sao Paulo"},
    {"country": "Brazil", "region": "State of Rio de Janeiro", "city": "Rio de Janeiro"},
    {"country": "Brazil", "region": "State of Minas Gerais", "city": "Belo Horizonte"},
    {"country": "Brazil", "region": "State of Parana", "city": "Curitiba"},
    {"country": "Brazil", "region": "State of Rio Grande do Sul", "city": "Porto Alegre"},
    {"country": "Brazil", "region": "State of Bahia", "city": "Salvador"},
    {"country": "Brazil", "region": "Federal District", "city": "Brasilia"},
    {"country": "Brazil", "region": "State of Pernambuco", "city": "Recife"},
    {"country": "Brazil", "region": "State of Santa Catarina", "city": "Florianopolis"},
    {"country": "Brazil", "region": "State of Goias", "city": "Goiania"},
    {"country": "United States", "region": "Virginia", "city": "Ashburn"},  # bots: data centre
)
GEO_SHARE = np.array([0.32, 0.13, 0.11, 0.08, 0.08, 0.07, 0.06, 0.05, 0.05, 0.05])
BOT_GEO = len(GEOS) - 1
DIRECT_TOUCH = ("(direct)", "(none)", "(direct)")
UTM_TYPOS = {"meta": "facebok", "google": "gogle", "linkedin": "linkdin"}
PLAN_BY_SIZE = ("starter", "pro", "business", "business")
MRR = {"starter": 149.0, "pro": 349.0, "business": 799.0}
PLATFORM = {"meta": ("meta", 1.8, 0.011), "google_ads": ("google", 3.5, 0.045)}
PLATFORM |= {"linkedin": ("linkedin", 9.0, 0.006)}  # channel -> (ads platform, CPC BRL, CTR)


def iso(ts: float) -> str:
    moment = datetime.fromtimestamp(ts, UTC)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


# --- tagging -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tag:
    """Campaign tags exactly as they arrived (possibly dirty), plus how they were planted."""

    campaign: str
    source: str
    medium: str
    content: str
    term: str | None
    source_status: str  # canonical | known_variant | unknown
    medium_status: str

    def query(self) -> str:
        pairs = [("utm_source", self.source), ("utm_medium", self.medium)]
        pairs += [("utm_campaign", self.campaign), ("utm_content", self.content)]
        if self.term:
            pairs.append(("utm_term", self.term))
        return urlencode(pairs)

    def collected(self) -> dict[str, str | None]:
        return {
            "manual_campaign_name": self.campaign,
            "manual_source": self.source,
            "manual_medium": self.medium,
            "manual_content": self.content,
            "manual_term": self.term,
        }


class Tagger:
    """Draws UTM values for a paid click, planting variants, typos and stripped tags."""

    def __init__(self, cfg: SimConfig, rng: np.random.Generator, vocabulary: dict) -> None:
        self.cfg, self.rng = cfg, rng
        self.variants = {
            "utm_source": {k: list(v or []) for k, v in vocabulary["utm_source"].items()},
            "utm_medium": {k: list(v or []) for k, v in vocabulary["utm_medium"].items()},
        }

    def _case(self, value: str) -> str:
        return (value, value.title(), value.upper())[int(self.rng.integers(0, 3))]

    def _value(self, field: str, canonical: str, *, typos: bool) -> tuple[str, str]:
        r = self.rng.random()
        if typos and r < self.cfg.utm_unknown_rate:
            return UTM_TYPOS[canonical], "unknown"
        if r < self.cfg.utm_unknown_rate + self.cfg.utm_variant_rate:
            options = [canonical, *self.variants[field][canonical]]
            value = self._case(str(options[int(self.rng.integers(0, len(options)))]))
            return value, "canonical" if value == canonical else "known_variant"
        return canonical, "canonical"

    def tag(self, channel: Channel) -> tuple[Tag | None, str]:
        """Return (tag or None if stripped, campaign) for a paid click on `channel`."""
        campaign = channel.campaigns[int(self.rng.integers(0, len(channel.campaigns)))]
        if self.rng.random() < self.cfg.utm_stripped_rate:
            return None, campaign
        source, s_status = self._value("utm_source", channel.source, typos=True)
        medium, m_status = self._value("utm_medium", channel.medium, typos=False)
        content = f"ad_{int(self.rng.integers(1, 13)):02d}"
        term = "software financeiro" if channel.key == "google_ads" else None
        return Tag(campaign, source, medium, content, term, s_status, m_status), campaign


# --- GA4 -------------------------------------------------------------------------------------


class Hit:
    """One GA4 export row before rendering."""

    __slots__ = (
        "ts", "name", "cookie", "consent", "sid", "snum", "page", "title", "referrer", "form_id",
        "device", "geo", "first_touch", "tag", "engagement", "lag", "person",
    )  # fmt: skip

    def __init__(self, ts, name, cookie, consent, sid, snum, page, title, referrer, form_id,
                 device, geo, first_touch, tag, engagement, person):  # fmt: skip
        self.ts, self.name, self.cookie, self.consent = ts, name, cookie, consent
        self.sid, self.snum, self.page, self.title = sid, snum, page, title
        self.referrer, self.form_id, self.device, self.geo = referrer, form_id, device, geo
        self.first_touch, self.tag, self.engagement = first_touch, tag, engagement
        self.lag, self.person = 0, person


class Cookie:
    __slots__ = ("id", "sessions", "first_touch", "device")

    def __init__(self, client_id: str, first_touch: tuple[str, str, str], device: int) -> None:
        self.id, self.sessions, self.first_touch, self.device = client_id, 0, first_touch, device


@dataclass
class LeadWeb:
    """What the web layer hands to the CRM for one lead."""

    ga_client_id: str | None
    page_url: str
    tag: Tag | None
    second_ts: float | None = None
    second_form: str | None = None
    second_client_id: str | None = None


@dataclass
class WebWorld:
    hits: list[Hit] = field(default_factory=list)
    leads: list[LeadWeb] = field(default_factory=list)
    # (client id, person id, kind): primary_device | second_device | anonymous | bot
    cookies: list[tuple[str, int, str]] = field(default_factory=list)
    paid_landings: Counter = field(default_factory=Counter)  # (campaign, local day) -> landings
    counts: Counter = field(default_factory=Counter)


class WebGenerator:
    def __init__(self, cfg: SimConfig, rng: np.random.Generator, tagger: Tagger) -> None:
        self.cfg, self.rng, self.tagger = cfg, rng, tagger
        self.world = WebWorld()
        self.offset = cfg.utc_offset_hours * 3600.0

    def local_day(self, ts: float) -> int:
        return int((ts + self.offset) // DAY)

    def _cookie(self, first_seen: float, touch: tuple[str, str, str], device: int) -> Cookie:
        client_id = f"{int(self.rng.integers(100_000_000, 2_000_000_000))}.{int(first_seen)}"
        return Cookie(client_id, touch, device)

    def _pages(self, n: int, s: float) -> list[str]:
        pages = []
        for _ in range(n):
            if self.rng.random() < 0.10 + 0.45 * s:
                pages.append(PRICING_PATH)
            else:
                pages.append(GENERIC_PATHS[int(self.rng.integers(0, len(GENERIC_PATHS)))])
        return pages

    def session(
        self,
        start: float,
        cookie: Cookie,
        consent: bool,
        pages: list[str],
        geo: int,
        person: int,
        *,
        tag: Tag | None = None,
        referrer: str | None = None,
        form_id: str | None = None,
        end: float | None = None,
        bot: bool = False,
    ) -> None:
        """Emit one session. With `end`, the session is placed so that it ends exactly at `end`
        (the form submission, which must coincide with the CRM's lead creation)."""
        rng, hits = self.rng, self.world.hits
        gaps = rng.uniform(1, 3, size=len(pages)) if bot else 20 + rng.exponential(70, len(pages))
        times = np.concatenate([[0.0], np.cumsum(gaps[:-1])])
        if end is not None:
            start = end - times[-1] - float(rng.uniform(5, 60))
        cookie.sessions += 1
        sid, snum = int(start), cookie.sessions
        first_query = f"?{tag.query()}" if tag else ""
        landing = f"{SITE}{pages[0]}{first_query}"
        touch = cookie.first_touch
        args = (cookie.id, consent, sid, snum)
        session_hits = []
        if snum == 1:
            session_hits.append(
                Hit(
                    start,
                    "first_visit",
                    *args,
                    landing,
                    None,
                    None,
                    None,
                    cookie.device,
                    geo,
                    touch,
                    tag,
                    0,
                    person,
                )  # fmt: skip
            )
        session_hits.append(
            Hit(
                start,
                "session_start",
                *args,
                landing,
                None,
                None,
                None,
                cookie.device,
                geo,
                touch,
                tag,
                0,
                person,
            )  # fmt: skip
        )
        for k, path in enumerate(pages):
            location = landing if k == 0 else f"{SITE}{path}"
            engagement = 0 if bot else int(rng.gamma(2.0, 15_000))
            session_hits.append(
                Hit(
                    start + times[k],
                    "page_view",
                    *args,
                    location,
                    TITLES.get(path, "CaixaFlow"),
                    referrer if k == 0 else None,
                    None,
                    cookie.device,
                    geo,
                    touch,
                    tag if k == 0 else None,
                    engagement,
                    person,
                )  # fmt: skip
            )
        if form_id is not None:
            lead_ts = end if end is not None else start + times[-1] + float(rng.uniform(5, 60))
            session_hits.append(
                Hit(
                    lead_ts,
                    "generate_lead",
                    *args,
                    f"{SITE}{pages[-1]}",
                    None,
                    None,
                    form_id,
                    cookie.device,
                    geo,
                    touch,
                    None,
                    0,
                    person,
                )  # fmt: skip
            )
        hits.extend(session_hits)

    # -- populations ---------------------------------------------------------------------------

    def _device(self, channel: Channel) -> int:
        mobile_share = 0.55 if channel.key == "meta" else 0.30
        group = MOBILE if self.rng.random() < mobile_share else DESKTOP
        return group[int(self.rng.integers(0, len(group)))]

    def _geo(self) -> int:
        return int(self.rng.choice(len(GEO_SHARE), p=GEO_SHARE / GEO_SHARE.sum()))

    def lead_journeys(self, leads: Leads) -> None:
        cfg, rng, world = self.cfg, self.rng, self.world
        for i in range(leads.n):
            channel = CHANNELS[leads.channel[i]]
            s = float(expit(leads.z[i]))
            consent = bool(leads.analytics_consent[i])
            created = float(leads.created[i])
            geo = self._geo()
            form = FORMS[leads.form[i]]
            tag, campaign = self.tagger.tag(channel) if channel.paid else (None, None)

            k_pre = 1 + int(rng.poisson(0.5 + 0.8 * s))
            earlier = np.sort(created - rng.uniform(3_600, 21 * DAY, size=k_pre - 1))
            first_seen = float(earlier[0]) if k_pre > 1 else created - 600
            if tag is not None:
                touch = (tag.campaign, tag.medium, tag.source)
            elif channel.paid:
                touch = DIRECT_TOUCH  # stripped tags: GA4 can't tell it was paid
            else:
                touch = channel.first_touch
            cookie = self._cookie(first_seen, touch, self._device(channel))
            world.cookies.append((cookie.id, i, "primary_device"))
            if channel.paid:
                world.paid_landings[(campaign, self.local_day(first_seen))] += 1

            landing_path = (
                FORM_PATH[form]
                if channel.paid
                else (
                    "/" if channel.key == "direct" else GENERIC_PATHS[4 + int(rng.integers(0, 3))]
                )
            )
            for j in range(k_pre):
                first, last = j == 0, j == k_pre - 1
                extra = self._pages(int(rng.poisson(0.6 + 1.0 * s)), s)
                pages = ([landing_path] if first else []) + extra
                if last:
                    pages.append(FORM_PATH[form])
                self.session(
                    float(earlier[j]) if not last else 0.0,
                    cookie,
                    consent,
                    pages or [FORM_PATH[form]],
                    geo,
                    i,
                    tag=tag if first else None,
                    referrer=channel.referrer if first else None,
                    form_id=form if last else None,
                    end=created if last else None,
                )

            web = LeadWeb(
                ga_client_id=cookie.id if consent else None,
                page_url=f"{SITE}{FORM_PATH[form]}",
                tag=tag,
            )

            mobile = None
            if leads.second_cookie[i]:
                mobile = self._cookie(created + DAY, DIRECT_TOUCH, MOBILE[int(rng.integers(0, 2))])
                world.cookies.append((mobile.id, i, "second_device"))
                world.counts["second_cookie_persons"] += 1

            # Post-lead sessions (and a possible second form fill), emitted in time order so that
            # ga_session_number stays chronological per cookie, as in GA4. Generated over the whole
            # outcome window for every lead: what happens after a launch lead's decision moment is
            # deferred to the response phase by `generate`, never drawn differently.
            window = cfg.outcome_window_days
            n_post = int(rng.poisson((0.4 + 2.2 * s) * window / 60))
            plan = [(created + float(t) * DAY, None) for t in rng.uniform(0.05, window, n_post)]
            if leads.second_submission[i]:
                second_form = ("ebook", "newsletter")[int(rng.integers(0, 2))]
                plan.append((created + float(leads.second_delay_days[i]) * DAY, second_form))
            for start, second_form in sorted(plan, key=lambda item: item[0]):
                if second_form is None:
                    device_cookie = mobile if (mobile and rng.random() < 0.4) else cookie
                    pages = self._pages(1 + int(rng.poisson(0.8 + 1.2 * s)), s)
                    self.session(start, device_cookie, consent, pages, geo, i)
                    continue
                pages = self._pages(int(rng.poisson(0.5)), s) + [FORM_PATH[second_form]]
                self.session(0.0, cookie, consent, pages, geo, i, form_id=second_form, end=start)
                web.second_ts, web.second_form = start, second_form
                web.second_client_id = cookie.id if consent else None
                world.counts["second_submissions"] += 1
            world.leads.append(web)

    def anonymous_visitors(self, n_leads: int, person_offset: int) -> int:
        cfg, rng, world = self.cfg, self.rng, self.world
        starts = month_starts(cfg)
        n = int(round(cfg.anon_visitors_per_lead * n_leads))
        share = np.array([0.22, 0.12, 0.04, 0.34, 0.10, 0.18])
        for k in range(n):
            person = person_offset + k
            channel = CHANNELS[int(rng.choice(len(CHANNELS), p=share))]
            consent = bool(rng.random() < cfg.analytics_consent)
            first_seen = float(rng.uniform(starts[0], starts[-1]))
            tag, campaign = self.tagger.tag(channel) if channel.paid else (None, None)
            touch = (
                (tag.campaign, tag.medium, tag.source)
                if tag
                else (DIRECT_TOUCH if channel.paid else channel.first_touch)
            )
            cookie = self._cookie(first_seen, touch, self._device(channel))
            world.cookies.append((cookie.id, person, "anonymous"))
            if channel.paid:
                world.paid_landings[(campaign, self.local_day(first_seen))] += 1
            geo = self._geo()
            landing = GENERIC_PATHS[int(rng.integers(0, len(GENERIC_PATHS)))]
            for j in range(1 + int(rng.poisson(0.3))):
                start = first_seen + (float(rng.uniform(1, 20)) * DAY if j else 0.0)
                pages = ([landing] if j == 0 else []) + self._pages(1 + int(rng.poisson(0.7)), 0.2)
                self.session(start, cookie, consent, pages, geo, person,
                             tag=tag if j == 0 else None,
                             referrer=channel.referrer if j == 0 else None)  # fmt: skip
        return n

    def bots(self, n_leads: int, person_offset: int) -> int:
        cfg, rng, world = self.cfg, self.rng, self.world
        starts = month_starts(cfg)
        n = int(round(cfg.bot_sessions_per_lead * n_leads))
        before = len(world.hits)
        for k in range(n):
            start = float(rng.uniform(starts[0], starts[-1]))
            cookie = self._cookie(start, DIRECT_TOUCH, BOT_DEVICE)
            world.cookies.append((cookie.id, person_offset + k, "bot"))
            pages = [GENERIC_PATHS[int(rng.integers(0, len(GENERIC_PATHS)))]
                     for _ in range(int(rng.integers(8, 41)))]  # fmt: skip
            self.session(start, cookie, True, pages, BOT_GEO, person_offset + k, bot=True)
            world.counts["bot_sessions"] += 1
        world.counts["bot_rows"] = len(world.hits) - before
        return n


# --- contract events (CRM, email, billing) ----------------------------------------------------


class Event:
    """One contract event before rendering. `clean` = safe to corrupt/duplicate (no dirty UTM)."""

    __slots__ = (
        "event_id", "event", "ts", "received", "source", "props", "clean", "lag", "person",
    )  # fmt: skip

    def __init__(self, event_id, event, ts, received, source, props,
                 clean=True, person=-1):  # fmt: skip
        self.event_id, self.event, self.ts, self.received = event_id, event, ts, received
        self.source, self.props, self.clean, self.lag = source, props, clean, 0.0
        self.person = person


class EventFactory:
    def __init__(self, rng: np.random.Generator) -> None:
        self.rng = rng

    def uuid(self) -> str:
        hi, lo = (int(x) for x in self.rng.integers(0, 2**63, size=2, dtype=np.int64))
        h = f"{hi:016x}{lo:016x}"
        return f"{h[:8]}-{h[8:12]}-4{h[13:16]}-{'89ab'[int(h[16], 16) % 4]}{h[17:20]}-{h[20:32]}"

    def make(self, event: str, source: str, ts: float, props: dict, clean: bool = True,
             person: int = -1) -> Event:  # fmt: skip
        received = ts + float(self.rng.uniform(0.3, 8.0))
        return Event(self.uuid(), event, ts, received, source, props, clean, person)


def crm_events(
    cfg: SimConfig, rng: np.random.Generator, leads: Leads, web: WebWorld, events: EventFactory
) -> tuple[list[Event], list[tuple[str, int, bool]]]:
    """Return (events, lead ids as (lead_id, person, is_primary)). Lead ids follow creation time."""
    submissions = []  # (ts, person, primary?)
    for i in range(leads.n):
        submissions.append((float(leads.created[i]), i, True))
        if web.leads[i].second_ts is not None:
            submissions.append((web.leads[i].second_ts, i, False))
    submissions.sort()
    lead_ids, primary_id = [], {}
    out: list[Event] = []
    for seq, (ts, i, primary) in enumerate(submissions, start=1):
        lead_id = f"L{seq:07d}"
        lead_ids.append((lead_id, i, primary))
        info = web.leads[i]
        consent = {1: True, 0: False, -1: None}[int(leads.marketing_consent[i])]
        tag = info.tag if primary else None
        props = {
            "lead_id": lead_id,
            "email": leads.email[i] if primary else leads.second_email[i],
            "first_name": leads.first_name[i],
            "last_name": leads.last_name[i],
            "phone": leads.phone[i],
            "company_name": leads.company[i],
            "company_domain": leads.domain[i],
            "company_size": COMPANY_SIZES[leads.size[i]],
            "role": ROLES[leads.role[i]],
            "form_id": FORMS[leads.form[i]] if primary else info.second_form,
            "page_url": info.page_url if primary else f"{SITE}{FORM_PATH[info.second_form]}",
            "ga_client_id": info.ga_client_id if primary else info.second_client_id,
            "utm_source": tag.source if tag else None,
            "utm_medium": tag.medium if tag else None,
            "utm_campaign": tag.campaign if tag else None,
            "utm_content": tag.content if tag else None,
            "utm_term": tag.term if tag else None,
            "consent_marketing": consent,
            "consent_captured_at": iso(ts) if consent is not None else None,
        }
        dirty = tag is not None and "known_variant" in (tag.source_status, tag.medium_status)
        dirty |= tag is not None and tag.source_status == "unknown"
        out.append(events.make("lead_created", "crm", ts + 1.5, props, clean=not dirty, person=i))
        if primary:
            primary_id[i] = lead_id

    for i in range(leads.n):
        s = float(expit(leads.z[i]))
        created = float(leads.created[i])
        # One process for both cohorts, over the whole outcome window. Phase 1 defers what a launch
        # lead does after its decision moment; drawing launch delays inside a shorter window would
        # make pre-decision behaviour differ between training and scoring (train/serve skew).
        lead_id = primary_id[i]
        form = FORMS[leads.form[i]]
        p_demo = 0.55 if form == "demo_request" else 0.03 + 0.12 * s
        if rng.random() < p_demo:
            delay = (
                rng.uniform(0.2, 3)
                if form == "demo_request"
                else rng.uniform(1, cfg.outcome_window_days)
            )
            ts = created + float(delay) * DAY
            meeting = iso(ts + float(rng.uniform(2, 7)) * DAY)
            props = {"lead_id": lead_id, "meeting_at": meeting}
            out.append(events.make("demo_booked", "crm", ts, props, person=i))
        p_trial = 0.9 if form == "free_trial" else 0.05 + 0.25 * s
        if rng.random() < p_trial:
            delay = 0.01 if form == "free_trial" else float(rng.uniform(1, cfg.outcome_window_days))
            plan = PLAN_BY_SIZE[leads.size[i]]
            props = {"lead_id": lead_id, "trial_account_id": f"T{i + 1:07d}", "plan_interest": plan}
            out.append(events.make("trial_started", "crm", created + delay * DAY, props, person=i))
    return out, lead_ids


def newsletter_dates(cfg: SimConfig) -> np.ndarray:
    """Bi-weekly newsletter sends: Tuesdays 10:00 local, through the end of the calendar."""
    starts = month_starts(cfg)
    first = starts[0] + 6 * DAY + 10 * 3600  # 2025-01-07 is a Tuesday
    return np.arange(first, starts[-1] + 90 * DAY, 14 * DAY)


def email_events(cfg: SimConfig, rng: np.random.Generator, leads: Leads,
                 events: EventFactory) -> list[Event]:  # fmt: skip
    out: list[Event] = []
    sends = newsletter_dates(cfg)
    seq = 0
    for i in range(leads.n):
        if leads.marketing_consent[i] != 1:
            continue  # BAU respects consent: no consent recorded = no email
        s = float(expit(leads.z[i]))
        created = float(leads.created[i])
        horizon = created + cfg.outcome_window_days * DAY
        address = leads.email[i].strip().lower()  # the ESP stores a normalised address
        schedule = [(created + 300.0, "onboarding", "onb_welcome")]
        for t in sends[(sends > created) & (sends <= horizon)]:
            day = datetime.fromtimestamp(t, UTC).strftime("%Y_%m_%d")
            schedule.append((float(t), "newsletter", f"nl_{day}"))
        for sent_at, list_name, campaign in schedule:
            seq += 1
            base = {"message_id": f"m-{seq:08d}", "campaign_id": campaign, "list": list_name,
                    "email": address}  # fmt: skip
            out.append(events.make("email_sent", "email", sent_at, dict(base), person=i))
            if rng.random() < 0.15 + 0.45 * s:
                opened = sent_at + float(rng.exponential(8 * 3600))
                if opened <= horizon:
                    out.append(events.make("email_opened", "email", opened, dict(base), person=i))
                    if rng.random() < 0.08 + 0.30 * s:
                        clicked = opened + float(rng.exponential(600))
                        url = f"{SITE}{PRICING_PATH if rng.random() < s else GENERIC_PATHS[4]}"
                        if clicked <= horizon:
                            out.append(events.make("email_clicked", "email", clicked,
                                                   {**base, "url": url}, person=i))  # fmt: skip
            if rng.random() < 0.004:
                unsubscribed = sent_at + float(rng.uniform(60, 3600))
                if unsubscribed <= horizon:
                    out.append(
                        events.make(
                            "email_unsubscribed", "email", unsubscribed, dict(base), person=i
                        )
                    )
                break
    return out


def billing_events(cfg: SimConfig, rng: np.random.Generator, leads: Leads,
                   events: EventFactory) -> tuple[list[Event], list[tuple[str, int]]]:  # fmt: skip
    """History conversions only: launch outcomes are revealed by the response phase."""
    out: list[Event] = []
    accounts = []
    for i in np.flatnonzero(leads.y0 & ~leads.launch):
        account_id = f"A{len(accounts) + 1:07d}"
        accounts.append((account_id, int(i)))
        plan = PLAN_BY_SIZE[leads.size[i]]
        # Within the 60-day window by construction: on conversion day d the subscription starts in
        # the half day before the d-day mark, so "converted within 60 days" is unambiguous.
        day = int(leads.conversion_day[i]) - float(rng.uniform(0, 0.5))
        ts = float(leads.created[i]) + day * DAY
        props = {
            "subscription_id": f"S{len(accounts):07d}",
            "account_id": account_id,
            "billing_email": leads.billing_email[i],
            "company_domain": leads.domain[i],
            "plan": plan,
            "mrr_brl": MRR[plan],
            "currency": "BRL",
        }
        out.append(events.make("subscription_started", "billing", ts, props, person=int(i)))
    return out, accounts


def launch_subscriptions(rng: np.random.Generator, leads: Leads) -> list[dict[str, object]]:
    """The subscription each launch lead *would* start if it converts (Y1 ⊇ Y0, monotone effect).

    Drawn in phase 1, with the same rules as history, so the world is generated once; the response
    phase only decides which of these happen, from the arm each lead actually got."""
    out = []
    for i in np.flatnonzero(leads.y1 & leads.launch):
        plan = PLAN_BY_SIZE[leads.size[i]]
        day = int(leads.conversion_day[i]) - float(rng.uniform(0, 0.5))
        out.append(
            {
                "person_id": int(i),
                "subscription_at": float(leads.created[i]) + day * DAY,
                "billing_email": leads.billing_email[i],
                "company_domain": leads.domain[i],
                "plan": plan,
                "mrr_brl": MRR[plan],
            }
        )
    return out


# --- ads -------------------------------------------------------------------------------------


def ads_rows(cfg: SimConfig, rng: np.random.Generator, web: WebWorld) -> list[dict[str, object]]:
    """Daily spend per campaign, consistent with the paid landings the web layer produced."""
    starts = month_starts(cfg)
    offset = cfg.utc_offset_hours * 3600.0
    # Journeys start weeks before the first lead, so spend starts at the first paid click.
    first_day = min([int((starts[0] + offset) // DAY)] + [day for _, day in web.paid_landings])
    last_day = int((starts[-1] + offset) // DAY)
    rows = []
    for channel in CHANNELS:
        if not channel.paid:
            continue
        platform, cpc, ctr = PLATFORM[channel.key]
        for campaign in channel.campaigns:
            campaign_id = str(120_000_000_000 + zlib.crc32(campaign.encode()))  # stable across runs
            for day in range(first_day, last_day):
                landings = web.paid_landings.get((campaign, day), 0)
                clicks = int(rng.poisson(landings * 1.4 + 2))
                spend = round(clicks * cpc * float(rng.lognormal(0, 0.15)), 2)
                impressions = int(clicks / ctr * float(rng.lognormal(0, 0.1)))
                date = datetime.fromtimestamp(day * DAY, UTC).date().isoformat()
                rows.append({
                    "date": date, "platform": platform, "campaign_id": campaign_id,
                    "campaign_name": campaign, "spend": f"{spend:.2f}",
                    "impressions": str(impressions), "clicks": str(clicks), "currency": "BRL",
                })  # fmt: skip
    return rows
