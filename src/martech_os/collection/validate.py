"""Validate incoming records against the committed data contracts.

Every rejection gets a reason from a fixed taxonomy, so the quarantine can be reported (and tested)
class by class instead of as a pile of stack traces.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fastjsonschema
import orjson

from martech_os import config
from martech_os.collection.contracts import EMAIL_PATTERN, GA4_VALUE_KEY, contract_relpath
from martech_os.collection.plan import TrackingPlan

# JSON Schema rule that failed -> quarantine reason.
RULE_REASONS = {
    "required": "missing_required_field",
    "type": "wrong_type",
    "format": "invalid_format",
    "pattern": "invalid_format",
    "enum": "invalid_value",
    "const": "invalid_value",
    "minLength": "invalid_value",
    "minimum": "out_of_range",
    "contains": "missing_required_param",
    "additionalProperties": "undeclared_field",
}
REASONS = (
    "malformed_json",
    "unknown_event",
    "missing_required_field",
    "missing_required_param",
    "wrong_type",
    "invalid_format",
    "invalid_value",
    "out_of_range",
    "undeclared_field",
    "other",
)


@dataclass(frozen=True)
class Rejection:
    reason: str
    path: str
    message: str


class ContractValidator:
    """Compiled validators for every (source, event) in the plan, read from the committed files."""

    def __init__(self, plan: TrackingPlan, root: Path | None = None) -> None:
        root = root or config.contracts_dir()
        self.plan = plan
        self._validators: dict[tuple[str, str], Any] = {}
        for spec in plan.events:
            schema = orjson.loads((root / contract_relpath(spec)).read_bytes())
            self._validators[(spec.source, spec.name)] = fastjsonschema.compile(
                schema, formats={"email": EMAIL_PATTERN}
            )
        self._ga4 = next(s.name for s in plan.sources.values() if s.format == "ga4_export")
        self._csv = next(e for e in plan.events if e.kind == "csv")

    # -- JSON records ---------------------------------------------------------------------------

    def check(self, source: str, record: Any) -> Rejection | None:
        """Validate one decoded record. None means it honours its contract."""
        name_key = "event_name" if source == self._ga4 else "event"
        if not isinstance(record, dict):
            return Rejection("wrong_type", "data", "record is not a JSON object")
        name = record.get(name_key)
        if name is None:
            return Rejection("missing_required_field", f"data.{name_key}", f"no {name_key}")
        validator = self._validators.get((source, name))
        if validator is None:
            return Rejection(
                "unknown_event",
                f"data.{name_key}",
                f"{name!r} is not in the tracking plan for source {source!r}",
            )
        try:
            validator(record)
        except fastjsonschema.JsonSchemaValueException as exc:
            if exc.rule == "contains" and source == self._ga4:
                return self._diagnose_ga4_params(name, record, exc)
            return Rejection(RULE_REASONS.get(exc.rule, "other"), exc.name, exc.message)
        return None

    def _diagnose_ga4_params(
        self, name: str, record: dict[str, Any], exc: fastjsonschema.JsonSchemaValueException
    ) -> Rejection:
        """`contains` only says 'a required param doesn't match' — say which one, and why."""
        spec = self.plan.get(self._ga4, name)
        params = {
            p.get("key"): p.get("value") or {}
            for p in record.get("event_params") or []
            if isinstance(p, dict)
        }
        for field in spec.required if spec else ():
            path = f"data.event_params.{field.name}"
            if field.name not in params:
                return Rejection(
                    "missing_required_param", path, f"required param {field.name!r} is missing"
                )
            value_key = GA4_VALUE_KEY[field.type]
            value = params[field.name].get(value_key)
            if value is None:
                return Rejection("wrong_type", path, f"param {field.name!r} must carry {value_key}")
            if field.enum is not None and value not in field.enum:
                return Rejection(
                    "invalid_value", path, f"param {field.name!r} = {value!r} not allowed"
                )
        return Rejection("missing_required_param", exc.name, exc.message)

    def parse_line(self, source: str, line: bytes) -> tuple[Any, Rejection | None]:
        try:
            record = orjson.loads(line)
        except orjson.JSONDecodeError as exc:
            return None, Rejection("malformed_json", "data", str(exc))
        return record, self.check(source, record)

    # -- CSV rows ---------------------------------------------------------------------------------

    def check_csv_row(self, row: dict[str, str]) -> tuple[dict[str, Any] | None, Rejection | None]:
        """Coerce CSV strings to their declared types, then validate them against the contract."""
        fields = {f.name: f for f in self._csv.fields}
        typed: dict[str, Any] = {}
        for name, value in row.items():
            field = fields.get(name)
            if value is None or value.strip() == "":
                if field is not None and field.required:
                    return None, Rejection("missing_required_field", f"data.{name}", "empty value")
                typed[name] = None
                continue
            try:
                if field is not None and field.type == "integer":
                    typed[name] = int(value)
                elif field is not None and field.type == "number":
                    typed[name] = float(value)
                else:
                    typed[name] = value
            except ValueError:
                return None, Rejection(
                    "wrong_type", f"data.{name}", f"{value!r} is not a valid {field.type}"
                )
        validator = self._validators[(self._csv.source, self._csv.name)]
        try:
            validator(typed)
        except fastjsonschema.JsonSchemaValueException as exc:
            return None, Rejection(RULE_REASONS.get(exc.rule, "other"), exc.name, exc.message)
        return typed, None
