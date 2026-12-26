"""Scorecard: how well the stack recovered the world the simulator planted.

The pipeline never reads the ground truth. This module is the one place that compares what each
layer (L1–L5) produced with what the simulator knows: every planted defect, every person behind
every record, every true outcome, every lead's potential outcomes. A check either *passes* (the
stack did what it must — e.g. quarantine exactly what was planted, or cover the true effect) or is
*informational* (a known, documented limit — e.g. a second device can't be linked without a login).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
from scipy.stats import chisquare, spearmanr, ttest_ind
from sklearn.metrics import roc_auc_score

from martech_os import config


@dataclass(frozen=True)
class Check:
    layer: str
    name: str
    result: str
    passed: bool | None  # None = informational (a documented limit, not a pass/fail)

    def __post_init__(self) -> None:
        if self.passed is not None:  # numpy booleans → plain bool
            object.__setattr__(self, "passed", bool(self.passed))


def _pct(numerator: float, denominator: float) -> str:
    return f"{100 * numerator / denominator:.1f}%" if denominator else "n/a"


class _Data:
    """Queries say `wh.` for the warehouse and `truth.` for the ground truth.

    The warehouse is opened with the default config: dbt-duckdb keeps it open in-process after
    `mos transform`, and DuckDB shares that instance only with an identical configuration."""

    def __init__(self, warehouse: Path, truth: Path) -> None:
        self.con = duckdb.connect(str(warehouse))
        self.catalog = self.con.execute("select current_database()").fetchall()[0][0]
        self.con.execute(f"attach '{truth}' as truth (read_only)")

    def rows(self, sql: str) -> list[tuple]:
        return self.con.execute(sql.replace("wh.", f'"{self.catalog}".')).fetchall()

    def one(self, sql: str) -> float:
        value = self.rows(sql)[0][0]
        return float(value or 0)

    def ledger(self, trap: str) -> dict[tuple[str, str], int]:
        return {
            (source, detail): int(planted)
            for source, detail, planted in self.rows(
                f"select source, detail, planted from truth.trap_ledger where trap = '{trap}'"
            )
        }

    def close(self) -> None:
        self.con.execute("detach truth")
        self.con.close()


def _collection(data: _Data) -> list[Check]:
    planted = data.ledger("malformed")
    caught = {
        (source, reason): int(n)
        for source, reason, n in data.rows(
            "select source, reason, count(*) from wh.raw.quarantine group by all"
        )
    }
    exact = sum(caught.get(key) == n for key, n in planted.items())
    extra = sum(n for key, n in caught.items() if key not in planted)
    audit = data.rows("select source, received, loaded, quarantined from wh.raw._load_audit")
    balanced = sum(received == loaded + quarantined for _, received, loaded, quarantined in audit)
    return [
        Check(
            "L1 collect",
            "quarantine = trap ledger",
            f"{exact}/{len(planted)} malformation classes caught exactly"
            + (f" · {extra} unexpected" if extra else ""),
            exact == len(planted) and extra == 0,
        ),
        Check(
            "L1 collect",
            "reconciliation",
            f"{balanced}/{len(audit)} sources: received = loaded + quarantined",
            balanced == len(audit),
        ),
    ]


def _cleaning(data: _Data) -> list[Check]:
    duplicates = data.ledger("duplicate_delivery")
    planted_dupes = sum(duplicates.values())
    removed = data.one(
        "select (select count(*) from wh.raw.crm_events)"
        " + (select count(*) from wh.raw.email_events)"
        " - (select count(*) from wh.staging.stg_crm__leads)"
        " - (select count(*) from wh.staging.stg_crm__demos)"
        " - (select count(*) from wh.staging.stg_crm__trials)"
        " - (select count(*) from wh.staging.stg_email__events)"
    )
    late_planted = data.ledger("late_arrival").get(("ga4", "arrives 1-3 days after it happened"), 0)
    late_kept = data.one("select count(*) from wh.staging.stg_ga4__events where is_late_arrival")

    bot_planted = data.ledger("bot").get(("ga4", "bot sessions"), 0)
    flagged, true_flags = data.rows("""
        select count(*), count(*) filter (where p.kind = 'bot')
        from wh.intermediate.int_ga4__sessions as s
        join truth.identity_map as m
            on m.record_type = 'ga4_client_id' and m.record_id = s.client_id
        join truth.persons as p on p.person_id = m.person_id
        where s.is_bot""")[0]

    utm_planted = data.ledger("utm")
    crm_utm = {
        (field, status): int(n)
        for field, status, n in data.rows("""
            select 'utm_source', utm_source_status, count(*)
            from wh.staging.stg_crm__leads group by 2
            union all
            select 'utm_medium', utm_medium_status, count(*)
            from wh.staging.stg_crm__leads group by 2""")
    }
    mapped_ok = all(
        crm_utm.get((field, "mapped"), 0) == utm_planted.get(("crm", f"{field}:known_variant"), 0)
        and crm_utm.get((field, "unknown"), 0) == utm_planted.get(("crm", f"{field}:unknown"), 0)
        for field in ("utm_source", "utm_medium")
    )
    mapped = sum(crm_utm.get((f, "mapped"), 0) for f in ("utm_source", "utm_medium"))
    unknown = sum(crm_utm.get((f, "unknown"), 0) for f in ("utm_source", "utm_medium"))
    return [
        Check(
            "L2 transform",
            "duplicate deliveries removed",
            f"{int(removed):,} / {planted_dupes:,} planted",
            int(removed) == planted_dupes,
        ),
        Check(
            "L2 transform",
            "late GA4 rows kept",
            f"{int(late_kept):,} / {late_planted:,} planted (incremental lookback window)",
            int(late_kept) == late_planted,
        ),
        Check(
            "L2 transform",
            "bot sessions filtered",
            f"precision {_pct(true_flags, flagged)} · recall {_pct(true_flags, bot_planted)} "
            f"({int(true_flags):,} / {bot_planted:,})",
            flagged == true_flags and true_flags >= 0.99 * bot_planted,
        ),
        Check(
            "L2 transform",
            "CRM UTMs mapped to the vocabulary",
            f"{mapped:,} known variants mapped · {unknown:,} unknown left unassigned "
            "(= trap ledger)",
            mapped_ok,
        ),
    ]


def _pairs(data: _Data, record_type: str, node_prefix: str, where: str = "") -> tuple[int, ...]:
    """Pairwise precision/recall inputs: same-person pairs found, predicted and true."""
    tp, predicted, actual = data.rows(f"""
        with matched as (
            select m.person_id as truth_person, p.person_id as found_person
            from truth.identity_map as m
            join wh.intermediate.int_identity__person_map as p
                on p.node = '{node_prefix}:' || m.record_id
            where m.record_type = '{record_type}' {where}
        ),
        cells as (select truth_person, found_person, count(*) as n from matched group by all)
        select
            coalesce(sum(n * (n - 1) / 2), 0),
            (select coalesce(sum(n * (n - 1) / 2), 0)
             from (select count(*) as n from matched group by found_person)),
            (select coalesce(sum(n * (n - 1) / 2), 0)
             from (select count(*) as n from matched group by truth_person))
        from cells""")[0]
    return int(tp), int(predicted), int(actual)


def _identity(data: _Data) -> list[Check]:
    tp, predicted, actual = _pairs(data, "crm_lead_id", "crm")
    # Contact → true person through any of its lead records (its first one may be in quarantine).
    contact_of = """
        select distinct m.person_id as truth_person, p.person_id as contact
        from wh.intermediate.int_identity__person_map as p
        join truth.identity_map as m
            on m.record_type = 'crm_lead_id' and p.node = 'crm:' || m.record_id
        where p.person_id in (select person_id from wh.marts.dim_contacts)"""
    cookies = {
        detail: (int(linked), int(total))
        for detail, linked, total in data.rows(f"""
            with contact_of as ({contact_of})
            select m.detail,
                   count(*) filter (where c.truth_person = m.person_id),
                   count(*)
            from truth.identity_map as m
            join wh.intermediate.int_identity__person_map as p on p.node = 'cookie:' || m.record_id
            left join contact_of as c on c.contact = p.person_id
            where m.record_type = 'ga4_client_id'
              and m.detail in ('primary_device', 'second_device')
            group by 1""")
    }
    primary, second = cookies.get("primary_device", (0, 0)), cookies.get("second_device", (0, 0))

    correct, total, linkable, naive = data.rows(f"""
        with contact_of as ({contact_of}),
        truth_account as (
            select record_id as billing_account_id, person_id from truth.identity_map
            where record_type = 'billing_account_id'
        ),
        subs as (
            select s.billing_account_id, s.billing_email_raw, t.person_id as truth_person
            from wh.staging.stg_billing__subscriptions as s
            join truth_account as t using (billing_account_id)
        ),
        linked as (
            select a.billing_account_id, c.truth_person
            from wh.marts.dim_accounts as a
            join contact_of as c on c.contact = a.first_contact_person_id
            where a.billing_account_id is not null
        ),
        naive as (
            select distinct s.billing_account_id
            from subs as s
            join wh.staging.stg_crm__leads as l on l.email_raw = s.billing_email_raw
            join wh.intermediate.int_identity__person_map as p on p.node = 'crm:' || l.lead_id
            join contact_of as c on c.contact = p.person_id
            where c.truth_person = s.truth_person
        )
        select
            (select count(*) from subs join linked using (billing_account_id)
             where linked.truth_person = subs.truth_person),
            (select count(*) from subs),
            (select count(*) from subs where truth_person in (select truth_person from contact_of)),
            (select count(*) from naive)""")[0]
    return [
        Check(
            "L2 transform",
            "identity: lead records → person",
            f"precision {_pct(tp, predicted)} · recall {_pct(tp, actual)} "
            f"({actual:,} same-person pairs)",
            tp == predicted == actual,
        ),
        Check(
            "L2 transform",
            "identity: GA4 cookies → contact",
            f"primary device {_pct(*primary)} · second device {_pct(*second)} "
            "(no login on the second device: unresolvable by design)",
            None,
        ),
        Check(
            "L2 transform",
            "subscriptions → right contact",
            f"{_pct(correct, total)} ({int(correct):,} / {int(total):,}; "
            f"{int(total - linkable)} lost their lead to quarantine) "
            f"vs {_pct(naive, total)} with a naive email join",
            correct == linkable,
        ),
    ]


def _labels(data: _Data) -> list[Check]:
    # A subscription that broke its contract is in quarantine, so its customer looks like a
    # non-buyer: a real cost of quarantine, counted instead of hidden.
    agree, history, lost_billing, lost_leads = data.rows("""
        with quarantined_accounts as (
            select m.person_id
            from wh.raw.quarantine as q
            join truth.identity_map as m
                on m.record_type = 'billing_account_id'
                and m.record_id = json_extract_string(q.payload, '$.properties.account_id')
            where q.source = 'billing'
        ),
        joined as (
            select f.converted_60d, o.y0, o.person_id in (from quarantined_accounts) as lost
            from wh.marts.fct_leads as f
            join truth.lead_outcomes as o on o.primary_lead_id = f.lead_id
            where o.cohort = 'history'
        )
        select
            count(*) filter (where converted_60d = y0),
            count(*),
            count(*) filter (where converted_60d != y0 and lost),
            (select count(*) from truth.lead_outcomes as o
             where o.primary_lead_id not in (select lead_id from wh.marts.fct_leads))
        from joined""")[0]
    channel_ok, channel_total = data.rows("""
        select count(*) filter (where f.acquisition_channel = o.channel), count(*)
        from wh.marts.fct_leads as f
        join truth.lead_outcomes as o on o.primary_lead_id = f.lead_id""")[0]
    return [
        Check(
            "L2 transform",
            "conversion label vs truth (Y0)",
            f"{int(agree):,} / {int(history):,} history leads · "
            f"{int(lost_billing)} customers hidden by a quarantined subscription · "
            f"{int(lost_leads):,} leads lost to quarantine",
            agree + lost_billing == history,
        ),
        Check(
            "L2 transform",
            "acquisition channel vs truth",
            f"{_pct(channel_ok, channel_total)} — misses: no analytics consent (unknown), "
            "paid clicks with stripped UTMs (direct)",
            None,
        ),
    ]


def _scoring(data: _Data) -> list[Check]:
    """L3 graded on the launch cohort — leads the model never saw, from a later period — against
    their true outcome without nurture (Y0), and against the planted uplift."""
    if not data.one(
        "select count(*) from information_schema.tables "
        "where table_schema = 'ml' and table_name = 'lead_scores'"
    ):
        return []
    rows = data.rows("""
        select s.score, s.decile, o.y0, o.p0, o.tau, f.is_eligible_for_nurture
        from wh.ml.lead_scores as s
        join truth.lead_outcomes as o on o.primary_lead_id = s.lead_id
        join wh.marts.fct_leads as f on f.lead_id = s.lead_id
        where s.cohort = 'launch'""")
    if not rows:
        return []
    score, decile, y0, p0, tau, eligible = (np.array(c) for c in zip(*rows, strict=True))
    y0 = y0.astype(int)
    validation = data.one("""
        select value from wh.ml.model_metrics
        where model = 'logistic' and split = 'validation' and metric = 'roc_auc'""")
    launch_auc = roc_auc_score(y0, score) if 0 < y0.sum() < len(y0) else float("nan")
    ceiling = roc_auc_score(y0, p0) if 0 < y0.sum() < len(y0) else float("nan")
    rho = spearmanr(score, p0).statistic
    eligible = eligible.astype(bool)
    by_decile = [
        100 * tau[eligible & (decile == d)].mean() if (eligible & (decile == d)).any() else np.nan
        for d in range(1, 11)
    ]
    peak = int(np.nanargmax(by_decile)) + 1
    return [
        Check(
            "L3 score",
            "out-of-time AUC on the launch cohort",
            f"{launch_auc:.3f} vs {validation:.3f} in validation · ceiling {ceiling:.3f} "
            f"(the true p0) · Spearman(score, p0) {rho:.2f}",
            None,
        ),
        Check(
            "L3 score",
            "propensity ≠ uplift (true τ by decile)",
            "top→bottom: "
            + " ".join(f"{v:.1f}" for v in by_decile)
            + f" p.p. · peaks in decile {peak}, not 1 → treat the persuadable middle (L5)",
            None,
        ),
    ]


def _activation(data: _Data) -> list[Check]:
    """L4 graded against the truth: the consent gate, the randomisation, and the target L5 must hit.

    Reads the destination ESP too — the nurture list is what the world reacted to."""
    has_assignments = data.one(
        "select count(*) from information_schema.tables "
        "where table_schema = 'activation' and table_name = 'assignments'"
    ) and data.one("select count(*) from wh.activation.assignments")
    destinations = config.destinations_path()
    if not has_assignments or not destinations.exists():
        return []
    from martech_os.activation.assign import Experiment

    data.con.execute(f"attach '{destinations}' as dest (read_only)")
    try:
        # Through any lead record of the person: a contact whose first form was quarantined is
        # known to the stack by a later one.
        listed_without_consent, listed = data.rows("""
            select
                count(*) filter (where o.marketing_consent is distinct from true),
                count(*)
            from dest.esp.list_members as m
            join truth.identity_map as i
                on i.record_type = 'crm_lead_id' and i.record_id = m.lead_id
            join truth.lead_outcomes as o on o.person_id = i.person_id""")[0]
    finally:
        data.con.execute("detach dest")

    share = Experiment.from_rules().holdout_share
    treated, holdout = (
        int(n)
        for n in data.rows("""
        select count(*) filter (where arm = 'treatment'), count(*) filter (where arm = 'holdout')
        from wh.activation.assignments""")[0]
    )
    total = treated + holdout
    srm_p = chisquare([treated, holdout], [total * (1 - share), total * share]).pvalue
    worst = data.one(f"""
        select max(abs(holdout_share - {share})) from (
            select avg((arm = 'holdout')::int) as holdout_share
            from wh.activation.assignments where arm != 'not_eligible' group by stratum)""")
    arms = data.rows("""
        select a.arm, o.p0, o.y0::int, o.y1::int, o.tau
        from wh.activation.assignments as a
        join truth.lead_outcomes as o on o.primary_lead_id = a.lead_id
        where a.arm in ('treatment', 'holdout')""")
    arm = np.array([r[0] for r in arms])
    p0, y0, y1, tau = (np.array([r[i] for r in arms], dtype=float) for i in (1, 2, 3, 4))
    pooled = np.sqrt((p0[arm == "treatment"].var() + p0[arm == "holdout"].var()) / 2)
    smd = (p0[arm == "treatment"].mean() - p0[arm == "holdout"].mean()) / pooled
    # Randomisation makes any imbalance chance: judge it against the sampling noise of its size.
    balance_p = ttest_ind(p0[arm == "treatment"], p0[arm == "holdout"], equal_var=False).pvalue
    protected = data.rows(
        "select count(*), count(*) filter (where protected_before = protected_after) "
        "from wh.activation.sync_batches"
    )[0]
    return [
        Check(
            "L4 activate",
            "consent gate",
            f"{int(listed_without_consent)} of {int(listed):,} leads on the nurture list lack "
            "true marketing consent",
            listed_without_consent == 0,
        ),
        Check(
            "L4 activate",
            "randomisation (SRM)",
            f"{treated:,} treatment / {holdout:,} holdout ({holdout / total:.1%} vs {share:.0%} "
            f"planned) · χ² p = {srm_p:.2f} · worst stratum off by {worst:.1%}",
            srm_p > 0.001,
        ),
        Check(
            "L4 activate",
            "balance on the true baseline (p0)",
            f"standardised difference {smd:+.3f} between arms · Welch p = {balance_p:.2f} "
            "(chance-level, as randomisation implies)",
            balance_p > 0.001,
        ),
        Check(
            "L4 activate",
            "write-back rules",
            f"{int(protected[1])}/{int(protected[0])} sync batches left every sales-owned CRM "
            "field unchanged",
            protected[0] == protected[1],
        ),
        Check(
            "L4 activate",
            "true effect to recover (L5)",
            f"SATE {100 * (y1 - y0).mean():+.2f} p.p. on the {total:,} randomised leads "
            f"(expected {100 * tau.mean():+.2f} p.p.) — L5's estimate must cover it",
            None,
        ),
    ]


def _measurement(data: _Data) -> list[Check]:
    """L5 graded against the truth: does the interval cover the effect the world really had?

    The analysis never saw the truth; here its outputs (`measurement.*`) meet the potential
    outcomes Y1/Y0 of every randomised lead."""
    has_estimates = data.one(
        "select count(*) from information_schema.tables "
        "where table_schema = 'measurement' and table_name = 'estimates'"
    )
    if not has_estimates:
        return []
    estimates = {
        method: (effect, low, high, se)
        for method, effect, low, high, se in data.rows(
            "select method, effect, ci_low, ci_high, se from wh.measurement.estimates"
        )
    }
    truth = data.rows("""
        select e.score_decile, count(*), avg(o.y1::int - o.y0::int), avg(o.tau)
        from wh.marts.fct_experiment as e
        join truth.lead_outcomes as o on o.primary_lead_id = e.lead_id
        where e.arm in ('treatment', 'holdout')
        group by 1 order by 1""")
    n = np.array([r[1] for r in truth], dtype=float)
    sate_by_decile = np.array([r[2] for r in truth], dtype=float)
    tau_by_decile = dict(zip((int(r[0]) for r in truth), (float(r[3]) for r in truth), strict=True))
    sate = float((n * sate_by_decile).sum() / n.sum())

    effect, low, high, se = estimates["stratified"]
    plain_se = estimates["difference in means"][3]
    adjusted_se = estimates["adjusted (Lin, HC2)"][3]
    deciles = data.rows(
        "select score_decile, effect, ci_low, ci_high from wh.measurement.effects_by_decile "
        "order by score_decile"
    )
    covered = sum(lo <= s <= hi for (_, _, lo, hi), s in zip(deciles, sate_by_decile, strict=True))
    rho = spearmanr([d[1] for d in deciles], sate_by_decile).statistic

    # Every policy re-evaluated on the true uplift — the measured gain of an effect-selected set is
    # inflated by the selection itself (winner's curse).
    policies = data.rows(
        "select policy, deciles, nurtured_leads, incremental_conversions, recommended "
        "from wh.measurement.targeting_policy"
    )
    eligible = dict(zip((int(r[0]) for r in truth), n, strict=True))

    def true_gain(spec: str) -> float:
        chosen = [int(d) for d in spec.split(", ") if d.isdigit()]
        return sum(tau_by_decile[d] * eligible[d] for d in chosen)

    gains = {name: true_gain(spec) for name, spec, *_ in policies}
    recommended = next(row for row in policies if row[4])
    top = next(row for row in policies if row[1] == "1, 2, 3")
    label = {name: "everyone" if spec.count(",") == 9 else "top 1–3" if spec == "1, 2, 3"
             else "selected" for name, spec, *_ in policies}  # fmt: skip
    summary = " · ".join(
        f"{label[name]} {gains[name]:.0f} (measured {measured:.0f})"
        for name, _, _, measured, _ in policies
    )
    return [
        Check(
            "L5 measure",
            "95% CI covers the true effect",
            f"estimate {100 * effect:+.2f} p.p. [{100 * low:+.2f}, {100 * high:+.2f}] vs SATE "
            f"{100 * sate:+.2f} p.p. · error {100 * (effect - sate):+.2f} p.p. "
            f"({(effect - sate) / se:+.1f} SE)",
            low <= sate <= high,
        ),
        Check(
            "L5 measure",
            "variance reduction",
            f"SE {1 - se / plain_se:.1%} smaller than a plain difference (stratified) · "
            f"{1 - adjusted_se / plain_se:.1%} (Lin/HC2) — the score already carries the "
            "covariates' signal",
            None,
        ),
        Check(
            "L5 measure",
            "effect by decile vs true uplift",
            f"{covered}/{len(deciles)} decile CIs cover the decile's true effect · Spearman ρ = "
            f"{rho:+.2f} (true uplift ranges {100 * min(tau_by_decile.values()):.1f}–"
            f"{100 * max(tau_by_decile.values()):.1f} p.p.: little gradient to find)",
            None,
        ),
        Check(
            "L5 measure",
            "recommended policy vs top of score",
            f"true incremental conversions: {summary} · recommended: {label[recommended[0]]}",
            gains[recommended[0]] >= gains[top[0]],
        ),
    ]


def available() -> bool:
    """Both the warehouse and the simulator's truth file exist."""
    return config.warehouse_path().exists() and config.truth_path().exists()


def build(warehouse: Path | None = None, truth: Path | None = None) -> list[Check]:
    warehouse = warehouse or config.warehouse_path()
    truth = truth or config.truth_path()
    data = _Data(warehouse, truth)
    try:
        return (
            _collection(data)
            + _cleaning(data)
            + _identity(data)
            + _labels(data)
            + _scoring(data)
            + _activation(data)
            + _measurement(data)
        )
    finally:
        data.close()


def render(checks: list[Check]) -> list[str]:
    icon = {True: "✓", False: "✗", None: "·"}
    lines, layer = [], None
    for check in checks:
        if check.layer != layer:
            layer = check.layer
            lines.append(f"  {layer}")
        lines.append(f"    {icon[check.passed]} {check.name:<36} {check.result}")
    return lines
