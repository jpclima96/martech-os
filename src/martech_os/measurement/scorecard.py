"""Scorecard: how well the stack's data layers recovered the world the simulator planted.

The pipeline never reads the ground truth. This module is the one place that compares what L1 and
L2 produced with what the simulator knows: every planted defect, every person behind every record,
every true outcome. A check either *passes* (the stack did what it must — e.g. quarantine exactly
what was planted) or is *informational* (a known, documented limit — e.g. a second device can't be
linked without a login).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb

from martech_os import config


@dataclass(frozen=True)
class Check:
    layer: str
    name: str
    result: str
    passed: bool | None  # None = informational (a documented limit, not a pass/fail)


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


def available() -> bool:
    """Both the warehouse and the simulator's truth file exist."""
    return config.warehouse_path().exists() and config.truth_path().exists()


def build(warehouse: Path | None = None, truth: Path | None = None) -> list[Check]:
    warehouse = warehouse or config.warehouse_path()
    truth = truth or config.truth_path()
    data = _Data(warehouse, truth)
    try:
        return _collection(data) + _cleaning(data) + _identity(data) + _labels(data)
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
