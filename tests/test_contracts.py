"""Tracking plan → contracts → validator."""

import copy

import pytest
import yaml

from martech_os import config
from martech_os.collection.contracts import check_contracts, check_docs
from martech_os.collection.plan import TrackingPlanError, default_plan, parse_plan
from martech_os.collection.validate import ContractValidator


@pytest.fixture(scope="module")
def validator():
    return ContractValidator(default_plan())


def _raw_plan():
    with (config.tracking_dir() / "tracking_plan.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def test_committed_contracts_and_docs_match_the_plan():
    plan = default_plan()
    assert check_contracts(plan) + check_docs(plan) == []


def test_ga4_may_not_collect_pii():
    raw = _raw_plan()
    raw["ga4_events"]["generate_lead"]["params"]["form_id"]["pii"] = True
    with pytest.raises(TrackingPlanError, match="PII is not allowed"):
        parse_plan(raw)


def test_plan_rejects_unknown_field_types():
    raw = _raw_plan()
    raw["events"]["lead_created"]["properties"]["email"]["type"] = "str"
    with pytest.raises(TrackingPlanError, match="type 'str'"):
        parse_plan(raw)


GA4_LEAD = {
    "event_date": "20250304",
    "event_timestamp": 1741094530123456,
    "event_name": "generate_lead",
    "event_params": [
        {"key": "form_id", "value": {"string_value": "demo_request"}},
        {"key": "page_location", "value": {"string_value": "https://www.caixaflow.example/demo"}},
        {"key": "ga_session_id", "value": {"int_value": 1741094400}},
        {"key": "ga_session_number", "value": {"int_value": 2}},
    ],
    "user_pseudo_id": "123.456",
    "privacy_info": {"analytics_storage": "Yes", "ads_storage": "Yes"},
    "stream_id": "4823917650",
    "platform": "WEB",
}
LEAD_CREATED = {
    "event_id": "e-1",
    "event": "lead_created",
    "event_time": "2025-03-04T13:22:10.123Z",
    "received_at": "2025-03-04T13:22:11.002Z",
    "source": "crm",
    "schema": "crm/lead_created/1-0-0",
    "properties": {
        "lead_id": "L0000001",
        "email": " Joao.Silva@Padaria-Sol.example ",  # whitespace + case tolerated; L2 normalises
        "company_size": "1-9",
        "role": "owner",
        "form_id": "ebook",
        "consent_marketing": None,
    },
}


def test_valid_records_pass(validator):
    assert validator.check("ga4", GA4_LEAD) is None
    assert validator.check("crm", LEAD_CREATED) is None


def _ga4(**changes):
    row = copy.deepcopy(GA4_LEAD)
    row.update(changes)
    return row


def _lead(**props):
    row = copy.deepcopy(LEAD_CREATED)
    row["properties"].update(props)
    return row


@pytest.mark.parametrize(
    ("source", "record", "reason"),
    [
        ("ga4", _ga4(event_name="page_veiw"), "unknown_event"),
        ("ga4", _ga4(event_timestamp="1741094530123456"), "wrong_type"),
        ("ga4", _ga4(event_params=GA4_LEAD["event_params"][1:]), "missing_required_param"),
        ("ga4", _ga4(platform="APP"), "invalid_value"),
        ("crm", _lead(email="joao.silva@"), "invalid_format"),
        ("crm", _lead(company_size="big"), "invalid_value"),
        ("crm", _lead(consent_marketing="yes"), "wrong_type"),
        ("crm", _lead(favourite_colour="blue"), "undeclared_field"),
    ],
)
def test_each_defect_gets_its_reason(validator, source, record, reason):
    rejection = validator.check(source, record)
    assert rejection is not None and rejection.reason == reason


def test_malformed_json_is_classified(validator):
    _, rejection = validator.parse_line("crm", b'{"event_id": "e-1", "eve')
    assert rejection.reason == "malformed_json"


def test_csv_rows_are_coerced_then_validated(validator):
    row = {"date": "2025-01-01", "platform": "meta", "campaign_id": "1", "campaign_name": "x",
           "spend": "10.50", "impressions": "900", "clicks": "12", "currency": "BRL"}  # fmt: skip
    typed, rejection = validator.check_csv_row(row)
    assert rejection is None and typed["spend"] == 10.5 and typed["clicks"] == 12
    assert validator.check_csv_row({**row, "spend": "-1.00"})[1].reason == "out_of_range"
    assert validator.check_csv_row({**row, "clicks": "n/a"})[1].reason == "wrong_type"
    assert validator.check_csv_row({**row, "date": ""})[1].reason == "missing_required_field"
