"""Generate data contracts (JSON Schema, draft-07) and the tracking-plan docs from the plan.

Contracts are committed to the repository: the *committed* file is the contract in force, and the
validator reads those files. `check_*` functions detect drift between the plan and what is
committed,
so a plan change without regenerated contracts fails CI.

Layout: tracking/contracts/<source>/<event>/<MODEL-REVISION-ADDITION>.json (SchemaVer).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from martech_os import config
from martech_os.collection.plan import EventSpec, Field, TrackingPlan

DIALECT = "http://json-schema.org/draft-07/schema#"
ID_PREFIX = "https://github.com/jpclima96/martech-os/blob/main/tracking/contracts/"
DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
GA4_DATE_PATTERN = r"^\d{8}$"
# Email check used by the validator: one @, a dot in the domain, surrounding whitespace tolerated
# (forms store what was typed; L2 normalises).
EMAIL_PATTERN = r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$"
GA4_VALUE_KEY = {"string": "string_value", "integer": "int_value", "number": "double_value"}
ENVELOPE = ("event_id", "event", "event_time", "received_at", "source", "schema", "properties")


def contract_relpath(spec: EventSpec) -> str:
    return f"{spec.source}/{spec.name}/{spec.version}.json"


def field_schema(field: Field, *, nullable: bool | None = None) -> dict[str, Any]:
    """JSON Schema for one field. Optional fields accept null (absent or empty upstream)."""
    nullable = (not field.required) if nullable is None else nullable
    if field.type == "date":
        schema: dict[str, Any] = {"type": "string", "pattern": DATE_PATTERN}
    elif field.type == "date-time":
        schema = {"type": "string", "format": "date-time"}
    else:
        schema = {"type": field.type}
    if field.format:
        schema["format"] = field.format
    if field.enum is not None:
        schema["enum"] = list(field.enum)
    if field.minimum is not None:
        schema["minimum"] = field.minimum
    if nullable:
        schema["type"] = [schema["type"], "null"]
        if "enum" in schema:
            schema["enum"] = [*schema["enum"], None]
    if field.pii:
        schema["x-pii"] = True
    if field.description:
        schema["description"] = field.description
    return schema


def _object_schema(fields: tuple[Field, ...]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [f.name for f in fields if f.required],
        "properties": {f.name: field_schema(f) for f in fields},
    }


def _header(spec: EventSpec) -> dict[str, Any]:
    header = {
        "$schema": DIALECT,
        "$id": ID_PREFIX + contract_relpath(spec),
        "title": f"{spec.source}.{spec.name}",
        "description": spec.description,
        "x-schema-ref": spec.schema_ref,
    }
    if spec.consent_purpose:
        header["x-consent-purpose"] = spec.consent_purpose
    return header


def event_schema(spec: EventSpec) -> dict[str, Any]:
    """Contract event: a fixed envelope plus strictly-typed properties."""
    return {
        **_header(spec),
        "type": "object",
        "additionalProperties": False,
        "required": list(ENVELOPE),
        "properties": {
            "event_id": {"type": "string", "minLength": 1},
            "event": {"const": spec.name},
            "event_time": {"type": "string", "format": "date-time"},
            "received_at": {"type": "string", "format": "date-time"},
            "source": {"const": spec.source},
            "schema": {"const": spec.schema_ref},
            "properties": _object_schema(spec.fields),
        },
    }


def csv_schema(spec: EventSpec) -> dict[str, Any]:
    """Flat row contract, applied after CSV values are coerced to their declared types."""
    return {**_header(spec), **_object_schema(spec.fields)}


def _ga4_param_value(field: Field) -> dict[str, Any]:
    key = GA4_VALUE_KEY[field.type]
    return {
        "type": "object",
        "required": [key],
        "properties": {key: field_schema(field, nullable=False)},
    }


def ga4_schema(spec: EventSpec) -> dict[str, Any]:
    """GA4 export row. We don't own the export schema (extra columns are allowed); we contract on
    the event name and on the event_params our tagging sends: required params must be present
    (`contains`) and every declared param must carry the right value type (`if/then`)."""
    generic_item = {
        "type": "object",
        "required": ["key", "value"],
        "properties": {
            "key": {"type": "string"},
            "value": {
                "type": "object",
                "properties": {
                    "string_value": {"type": ["string", "null"]},
                    "int_value": {"type": ["integer", "null"]},
                    "float_value": {"type": ["number", "null"]},
                    "double_value": {"type": ["number", "null"]},
                },
            },
        },
    }
    # Params that share a value schema share one `if`: equivalent to one `if` per param, but an
    # item now fails one condition per *type* instead of one per *param* — validators evaluate
    # `if` by trying it, so this is what keeps a 1M-row export fast.
    by_value: dict[str, tuple[dict[str, Any], list[str]]] = {}
    for f in spec.fields:
        value = _ga4_param_value(f)
        by_value.setdefault(json.dumps(value, sort_keys=True), (value, []))[1].append(f.name)
    typed_params = [
        {
            "if": {"properties": {"key": {"enum": keys} if len(keys) > 1 else {"const": keys[0]}}},
            "then": {"properties": {"value": value}},
        }
        for value, keys in by_value.values()
    ]
    required_params = [
        {
            "contains": {
                "type": "object",
                "required": ["key", "value"],
                "properties": {"key": {"const": f.name}, "value": _ga4_param_value(f)},
            }
        }
        for f in spec.required
    ]
    event_params: dict[str, Any] = {
        "type": "array",
        "items": {"allOf": [generic_item, *typed_params]},
    }
    if required_params:
        event_params["allOf"] = required_params
    consent = {"enum": ["Yes", "No", None]}
    return {
        **_header(spec),
        "type": "object",
        "additionalProperties": True,
        "required": [
            "event_date",
            "event_timestamp",
            "event_name",
            "event_params",
            "privacy_info",
            "stream_id",
            "platform",
        ],
        "properties": {
            "event_date": {"type": "string", "pattern": GA4_DATE_PATTERN},
            "event_timestamp": {"type": "integer", "minimum": 0},
            "event_name": {"const": spec.name},
            "event_params": event_params,
            "user_id": {"type": ["string", "null"]},
            "user_pseudo_id": {"type": ["string", "null"]},
            "privacy_info": {
                "type": "object",
                "properties": {
                    "analytics_storage": consent,
                    "ads_storage": consent,
                    "uses_transient_token": consent,
                },
            },
            "stream_id": {"type": "string"},
            "platform": {"const": "WEB"},
        },
    }


def build_contracts(plan: TrackingPlan) -> dict[str, dict[str, Any]]:
    builders = {"ga4": ga4_schema, "event": event_schema, "csv": csv_schema}
    return {contract_relpath(spec): builders[spec.kind](spec) for spec in plan.events}


def _dump(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def write_contracts(plan: TrackingPlan, root: Path | None = None) -> list[Path]:
    root = root or config.contracts_dir()
    expected = build_contracts(plan)
    for stale in set(_committed(root)) - set(expected):
        (root / stale).unlink()
    written = []
    for rel, schema in sorted(expected.items()):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_dump(schema), encoding="utf-8")
        written.append(path)
    return written


def _committed(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*.json")) if root.exists() else []


def check_contracts(plan: TrackingPlan, root: Path | None = None) -> list[str]:
    """Return human-readable drift problems; empty means contracts match the plan."""
    root = root or config.contracts_dir()
    expected = build_contracts(plan)
    committed = set(_committed(root))
    problems = [f"missing contract: {rel}" for rel in sorted(set(expected) - committed)]
    problems += [
        f"orphan contract (not in plan): {rel}" for rel in sorted(committed - set(expected))
    ]
    for rel in sorted(set(expected) & committed):
        if (root / rel).read_text(encoding="utf-8") != _dump(expected[rel]):
            problems.append(f"stale contract (plan changed, run `make contracts`): {rel}")
    return problems


# --- docs ------------------------------------------------------------------------------------


def _rules(field: Field) -> str:
    parts = []
    if field.enum is not None:
        parts.append(" · ".join(f"`{v}`" for v in field.enum))
    if field.format:
        parts.append(f"format `{field.format}`")
    if field.minimum is not None:
        parts.append(f"≥ {field.minimum:g}")
    return "; ".join(parts)


def _field_table(fields: tuple[Field, ...], label: str) -> list[str]:
    rows = [
        f"| {label} | Type | Required | PII | Rules | Description |",
        "|---|---|---|---|---|---|",
    ]
    for f in fields:
        rows.append(
            f"| `{f.name}` | {f.type} | {'yes' if f.required else ''} | {'🔒' if f.pii else ''} "
            f"| {_rules(f)} | {f.description} |"
        )
    return rows


def render_docs(plan: TrackingPlan) -> str:
    pii = sum(f.pii for e in plan.events for f in e.fields)
    lines = [
        "# Tracking plan",
        "",
        "> **Generated** from [`tracking/tracking_plan.yaml`](../tracking/tracking_plan.yaml) by "
        "`mos contracts docs` — do not edit by hand. CI fails if this file drifts from the plan.",
        "",
        f"**Client:** {plan.client}  ",
        f"**Plan version:** {plan.plan_version} · **Owner:** {plan.owner}  ",
        f"**Scope:** {len(plan.sources)} sources · {len(plan.events)} events · "
        f"{sum(len(e.fields) for e in plan.events)} fields ({pii} flagged as PII 🔒)",
        "",
        "## Sources",
        "",
        "| Source | System | Format | Owner | Landing | PII allowed |",
        "|---|---|---|---|---|---|",
    ]
    for s in plan.sources.values():
        lines.append(
            f"| `{s.name}` | {s.system} | {s.format} | {s.owner} | `{s.landing}` "
            f"| {'yes' if s.pii_allowed else '**no**'} |"
        )
    lines += [
        "",
        "## Contract envelope (CRM, email, billing)",
        "",
        "Every contract event shares the same envelope; `properties` is typed per event below.",
        "",
        "| Field | Type | Rule |",
        "|---|---|---|",
        "| `event_id` | string | unique per event; duplicates are deduplicated in L2 |",
        "| `event` | string | must match the event name |",
        "| `event_time` | date-time | when it happened (UTC) |",
        "| `received_at` | date-time | when the collector received it (UTC) |",
        "| `source` | string | must match the source |",
        "| `schema` | string | `<source>/<event>/<version>` — the contract in force |",
        "| `properties` | object | strict: undeclared properties are rejected |",
    ]
    titles = {"ga4": "GA4 events", "crm": "CRM events", "email": "Email events"}
    titles |= {"billing": "Billing events", "ads": "Ads export"}
    for source in plan.sources:
        specs = plan.for_source(source)
        if not specs:
            continue
        lines += ["", f"## {titles.get(source, source)} (`{source}`)"]
        for spec in specs.values():
            consent = f" · consent: **{spec.consent_purpose}**" if spec.consent_purpose else ""
            ref = contract_relpath(spec)
            lines += [
                "",
                f"### `{spec.name}` · v{spec.version}{consent}",
                "",
                spec.description,
                "",
                f"Contract: [`{ref}`](../tracking/contracts/{ref})",
                "",
            ]
            label = {"ga4": "Param", "event": "Property", "csv": "Column"}[spec.kind]
            lines += _field_table(spec.fields, label)
    return "\n".join(lines) + "\n"


def docs_path() -> Path:
    return config.docs_dir() / "tracking-plan.md"


def write_docs(plan: TrackingPlan) -> Path:
    path = docs_path()
    path.write_text(render_docs(plan), encoding="utf-8")
    return path


def check_docs(plan: TrackingPlan) -> list[str]:
    path = docs_path()
    if not path.exists() or path.read_text(encoding="utf-8") != render_docs(plan):
        return ["stale docs/tracking-plan.md (run `make contracts`)"]
    return []


# -- UTM vocabulary as a dbt seed ---------------------------------------------------------------
# L1 reports UTM values outside the vocabulary; L2 maps them. Both read the same YAML: the seed is
# generated from it (never edited by hand) and checked for drift like the contracts.


def utm_seed_path() -> Path:
    return config.dbt_project_dir() / "seeds" / "utm_vocabulary.csv"


def render_utm_seed(vocabulary: dict[str, dict[str, str]]) -> str:
    """One row per (field, lookup value): lookup values are lower-cased and trimmed variants."""
    lines = ["utm_field,lookup_value,canonical_value,is_canonical"]
    for field_name in sorted(vocabulary):
        for value, canonical in sorted(vocabulary[field_name].items()):
            is_canonical = "true" if value == canonical else "false"
            lines.append(f'{field_name},"{value}",{canonical},{is_canonical}')
    return "\n".join(lines) + "\n"


def write_utm_seed(vocabulary: dict[str, dict[str, str]]) -> Path:
    path = utm_seed_path()
    path.write_text(render_utm_seed(vocabulary), encoding="utf-8")
    return path


def check_utm_seed(vocabulary: dict[str, dict[str, str]]) -> list[str]:
    path = utm_seed_path()
    if not path.exists() or path.read_text(encoding="utf-8") != render_utm_seed(vocabulary):
        return ["stale warehouse/dbt/seeds/utm_vocabulary.csv (run `make contracts`)"]
    return []
