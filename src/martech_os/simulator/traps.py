"""Plant data-quality traps in exact numbers and record them in a ledger.

Exact counts (not coin flips) make the trap ledger a test oracle: L1 must quarantine exactly the
malformed records planted per (source, reason), and later layers are held to the duplicate, late,
identity and bot counts. Every malformed record carries exactly ONE defect, so the validator's
first error is, by construction, the planted reason.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import orjson

from martech_os.simulator.params import SimConfig

# reason -> which records may receive it (None = any record of the source)
MALFORMATIONS: dict[str, dict[str, str | None]] = {
    "ga4": {
        "missing_required_field": None,  # event_timestamp dropped
        "wrong_type": None,  # event_timestamp sent as a string
        "unknown_event": "page_view",  # tag typo: page_veiw
        "missing_required_param": "generate_lead",  # form_id param not sent
        "malformed_json": None,  # truncated line
    },
    "crm": {
        "missing_required_field": None,  # lead_id missing
        "invalid_format": "lead_created",  # email without domain
        "invalid_value": "lead_created",  # company_size outside the enum
        "wrong_type": "lead_created",  # consent_marketing sent as "yes"
    },
    "email": {
        "missing_required_field": None,  # event_id missing
        "unknown_event": None,  # email_bounced: not in the tracking plan
        "malformed_json": None,
    },
    "billing": {"wrong_type": None},  # mrr_brl formatted as "R$ 149,00"
    "ads": {"out_of_range": None, "wrong_type": None},  # negative spend; clicks = "n/a"
}


@dataclass
class TrapPlan:
    malformed: dict[int, str] = field(default_factory=dict)  # record index -> reason
    duplicates: set[int] = field(default_factory=set)
    late_days: dict[int, int] = field(default_factory=dict)


class Ledger:
    """What was planted, by (source, trap, detail)."""

    def __init__(self) -> None:
        self.counts: Counter[tuple[str, str, str]] = Counter()

    def add(self, source: str, trap: str, detail: str, n: int) -> None:
        self.counts[(source, trap, detail)] += int(n)

    def rows(self) -> list[dict[str, object]]:
        return [
            {"source": s, "trap": t, "detail": d, "planted": n}
            for (s, t, d), n in sorted(self.counts.items())
        ]

    def malformed(self) -> dict[tuple[str, str], int]:
        return {(s, d): n for (s, t, d), n in self.counts.items() if t == "malformed"}


def plan_traps(
    cfg: SimConfig,
    rng: np.random.Generator,
    source: str,
    names: list[str],
    clean: np.ndarray,
    ledger: Ledger,
    *,
    duplicate_rate: float = 0.0,
    late_rate: float = 0.0,
) -> TrapPlan:
    """Choose disjoint sets of records to corrupt, duplicate and delay."""
    plan = TrapPlan()
    names_arr = np.asarray(names)
    taken = np.zeros(len(names), dtype=bool)

    def pick(candidates: np.ndarray, rate: float) -> np.ndarray:
        k = min(len(candidates), max(cfg.min_trap_count, round(rate * len(candidates))))
        chosen = np.sort(rng.choice(candidates, size=k, replace=False)) if k else candidates[:0]
        taken[chosen] = True
        return chosen

    for reason, only in MALFORMATIONS[source].items():
        eligible = clean & ~taken
        if only is not None:
            eligible &= names_arr == only
        chosen = pick(np.flatnonzero(eligible), cfg.malformed_rate)
        plan.malformed.update({int(i): reason for i in chosen})
        ledger.add(source, "malformed", reason, len(chosen))
    if duplicate_rate:
        chosen = pick(np.flatnonzero(clean & ~taken), duplicate_rate)
        plan.duplicates = {int(i) for i in chosen}
        ledger.add(source, "duplicate_delivery", "same event_id delivered twice", len(chosen))
    if late_rate:
        chosen = pick(np.flatnonzero(~taken), late_rate)
        days = rng.integers(1, 4, size=len(chosen))
        plan.late_days = {int(i): int(d) for i, d in zip(chosen, days, strict=True)}
        ledger.add(source, "late_arrival", "arrives 1-3 days after it happened", len(chosen))
    return plan


# --- defects -----------------------------------------------------------------------------------


def _truncate(line: bytes) -> bytes:
    return line[: len(line) // 2]


def corrupt_ga4(row: dict, reason: str) -> bytes:
    if reason == "missing_required_field":
        del row["event_timestamp"]
    elif reason == "wrong_type":
        row["event_timestamp"] = str(row["event_timestamp"])
    elif reason == "unknown_event":
        row["event_name"] = "page_veiw"
    elif reason == "missing_required_param":
        row["event_params"] = [p for p in row["event_params"] if p["key"] != "form_id"]
    line = orjson.dumps(row)
    return _truncate(line) if reason == "malformed_json" else line


def corrupt_event(row: dict, reason: str) -> bytes:
    props = dict(row["properties"])
    row["properties"] = props
    source = row["source"]
    if reason == "missing_required_field":
        if source == "email":
            del row["event_id"]
        else:
            del props["lead_id"]
    elif reason == "invalid_format":
        props["email"] = props["email"].split("@")[0] + "@"
    elif reason == "invalid_value":
        props["company_size"] = "big"
    elif reason == "wrong_type":
        if source == "billing":
            props["mrr_brl"] = f"R$ {props['mrr_brl']:.2f}".replace(".", ",")
        else:
            props["consent_marketing"] = "yes"
    elif reason == "unknown_event":
        row["event"] = "email_bounced"
    line = orjson.dumps(row)
    return _truncate(line) if reason == "malformed_json" else line


def corrupt_ads(row: dict[str, str], reason: str) -> dict[str, str]:
    row = dict(row)
    if reason == "out_of_range":
        row["spend"] = f"{-(float(row['spend']) + 1):.2f}"  # strictly negative ("-0.00" is valid)
    elif reason == "wrong_type":
        row["clicks"] = "n/a"
    return row
