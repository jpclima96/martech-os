"""From the point-in-time feature mart to a model matrix.

The categorical vocabularies come from the tracking plan (the same enums the data contracts
enforce), so a new form type is a contract change first and a model change second — never a
silent new column.
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from martech_os.collection.plan import default_plan

CHANNEL_GROUPS = (
    "Paid Social",
    "Paid Search",
    "Organic Search",
    "Referral",
    "Direct",
    "Unassigned",
)
COUNTS = (
    "sessions",
    "page_views",
    "engagement_seconds",
    "pricing_page_views",
    "days_active",
    "first_seen_days_before_lead",
    "emails_opened",
    "emails_clicked",
    "repeat_form_fills",
)
FLAGS = ("booked_demo", "started_trial", "clicked_pricing")

# Human-readable reason codes, as a sales rep would read them next to a score.
LABELS = {
    "sessions": "visited the site {n}×",
    "page_views": "viewed {n} pages",
    "engagement_seconds": "spent {n}s reading",
    "pricing_page_views": "viewed pricing {n}×",
    "days_active": "active on {n} days",
    "first_seen_days_before_lead": "researched for {n} days before the form",
    "emails_opened": "opened {n} emails",
    "emails_clicked": "clicked {n} emails",
    "repeat_form_fills": "filled another form",
    "booked_demo": "booked a demo",
    "started_trial": "started a free trial",
    "clicked_pricing": "clicked through to pricing",
    "form_id=demo_request": "asked for a demo",
    "form_id=free_trial": "signed up for the trial form",
    "form_id=ebook": "downloaded the e-book",
    "form_id=newsletter": "joined the newsletter",
    "acquisition_channel_group=Paid Search": "came from paid search",
    "acquisition_channel_group=Paid Social": "came from paid social",
    "acquisition_channel_group=Organic Search": "came from organic search",
    "acquisition_channel_group=Referral": "came from a referral",
    "acquisition_channel_group=Direct": "came directly",
}


def vocabularies() -> dict[str, tuple[str, ...]]:
    """Category levels; the first level of each is the reference (dropped) category."""
    lead_created = default_plan().get("crm", "lead_created")
    assert lead_created is not None
    enums = {field.name: tuple(field.enum or ()) for field in lead_created.fields}
    return {
        "form_id": ("newsletter", *[v for v in enums["form_id"] if v != "newsletter"]),
        "company_size": enums["company_size"],
        "role": enums["role"],
        "acquisition_channel_group": CHANNEL_GROUPS,
    }


def load(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("select * from marts.fct_lead_features order by lead_id").df()


@dataclass(frozen=True)
class Design:
    """Column order and standardisation learnt on the training rows only."""

    columns: tuple[str, ...]
    means: np.ndarray
    stds: np.ndarray

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        return (raw_matrix(frame)[list(self.columns)].to_numpy(float) - self.means) / self.stds


def raw_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=frame.index)
    for column, levels in vocabularies().items():
        for level in levels[1:]:
            out[f"{column}={level}"] = (frame[column] == level).astype(float)
    for column in COUNTS:
        out[column] = np.log1p(frame[column].astype(float).clip(lower=0))
    for column in FLAGS:
        out[column] = frame[column].astype(float)
    return out


def fit_design(train: pd.DataFrame) -> Design:
    matrix = raw_matrix(train)
    stds = matrix.std(ddof=0).replace(0, 1.0)
    return Design(tuple(matrix.columns), matrix.mean().to_numpy(), stds.to_numpy())


# Columns that may carry weight in the model but explain nothing to a sales rep. "Unassigned"
# means no analytics consent (no cookie, so no web history): the model uses it as a missing-data
# indicator, not as a reason the lead is promising.
NOT_REASONS = frozenset({"acquisition_channel_group=Unassigned"})


def reason(column: str, row: dict[str, object]) -> str:
    template = LABELS.get(column)
    if template is None:
        name, _, level = column.partition("=")
        return f"{name.replace('_', ' ')}: {level}" if level else name.replace("_", " ")
    return template.format(n=int(row[column])) if column in COUNTS else template
