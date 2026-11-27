"""Load tracking/tracking_plan.yaml into typed objects, validating the plan itself.

A tracking plan with a typo (an unknown field type, a PII field on GA4, an event pointing at a
source that doesn't exist) would silently produce wrong contracts — so the plan is validated before
anything is generated from it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from martech_os import config

FIELD_TYPES = frozenset({"string", "integer", "number", "boolean", "date", "date-time"})
GA4_PARAM_TYPES = frozenset({"string", "integer", "number"})
FORMATS = frozenset({"email"})
FIELD_KEYS = frozenset({"type", "required", "format", "enum", "minimum", "pii", "description"})
SOURCE_FORMATS = frozenset({"ga4_export", "contract_events", "csv"})
SCHEMAVER = re.compile(r"^\d+-\d+-\d+$")  # MODEL-REVISION-ADDITION


class TrackingPlanError(ValueError):
    """The tracking plan itself is invalid."""


@dataclass(frozen=True)
class Field:
    name: str
    type: str
    required: bool = False
    format: str | None = None
    enum: tuple[Any, ...] | None = None
    minimum: float | None = None
    pii: bool = False
    description: str = ""


@dataclass(frozen=True)
class Source:
    name: str
    system: str
    format: str
    owner: str
    landing: str
    pii_allowed: bool


@dataclass(frozen=True)
class EventSpec:
    kind: str  # "ga4" (export rows) | "event" (contract envelope) | "csv" (flat rows)
    source: str
    name: str
    version: str
    description: str
    fields: tuple[Field, ...]
    consent_purpose: str | None = None

    @property
    def schema_ref(self) -> str:
        return f"{self.source}/{self.name}/{self.version}"

    @property
    def required(self) -> tuple[Field, ...]:
        return tuple(f for f in self.fields if f.required)


@dataclass(frozen=True)
class TrackingPlan:
    plan_version: str
    client: str
    owner: str
    sources: dict[str, Source]
    events: tuple[EventSpec, ...]

    def for_source(self, source: str) -> dict[str, EventSpec]:
        return {e.name: e for e in self.events if e.source == source}

    def get(self, source: str, name: str) -> EventSpec | None:
        return self.for_source(source).get(name)


def _fields(where: str, raw: dict[str, Any], *, allowed_types: frozenset[str], pii_ok: bool):
    if not isinstance(raw, dict) or not raw:
        raise TrackingPlanError(f"{where}: expected a non-empty mapping of fields")
    fields = []
    for name, spec in raw.items():
        at = f"{where}.{name}"
        if not isinstance(spec, dict):
            raise TrackingPlanError(f"{at}: expected a mapping")
        unknown = set(spec) - FIELD_KEYS
        if unknown:
            raise TrackingPlanError(f"{at}: unknown keys {sorted(unknown)}")
        ftype = spec.get("type")
        if ftype not in allowed_types:
            raise TrackingPlanError(f"{at}: type {ftype!r} not in {sorted(allowed_types)}")
        fmt = spec.get("format")
        if fmt is not None and fmt not in FORMATS:
            raise TrackingPlanError(f"{at}: format {fmt!r} not in {sorted(FORMATS)}")
        enum = spec.get("enum")
        if enum is not None and (not isinstance(enum, list) or not enum):
            raise TrackingPlanError(f"{at}: enum must be a non-empty list")
        pii = bool(spec.get("pii", False))
        if pii and not pii_ok:
            raise TrackingPlanError(f"{at}: PII is not allowed in this source")
        fields.append(
            Field(
                name=name,
                type=ftype,
                required=bool(spec.get("required", False)),
                format=fmt,
                enum=tuple(enum) if enum is not None else None,
                minimum=spec.get("minimum"),
                pii=pii,
                description=str(spec.get("description", "")).strip(),
            )
        )
    return tuple(fields)


def _version(where: str, value: Any) -> str:
    if not isinstance(value, str) or not SCHEMAVER.match(value):
        raise TrackingPlanError(f"{where}: version {value!r} is not SchemaVer (e.g. 1-0-0)")
    return value


def parse_plan(raw: dict[str, Any]) -> TrackingPlan:
    for key in ("plan_version", "client", "owner", "sources", "ga4_events", "events", "ads"):
        if key not in raw:
            raise TrackingPlanError(f"missing top-level key {key!r}")

    sources: dict[str, Source] = {}
    for name, spec in raw["sources"].items():
        if spec.get("format") not in SOURCE_FORMATS:
            raise TrackingPlanError(
                f"sources.{name}: format must be one of {sorted(SOURCE_FORMATS)}"
            )
        sources[name] = Source(
            name=name,
            system=spec["system"],
            format=spec["format"],
            owner=spec["owner"],
            landing=spec["landing"],
            pii_allowed=bool(spec.get("pii_allowed", False)),
        )

    def source_of_format(fmt: str) -> Source:
        matches = [s for s in sources.values() if s.format == fmt]
        if len(matches) != 1:
            raise TrackingPlanError(f"expected exactly one source with format {fmt!r}")
        return matches[0]

    events: list[EventSpec] = []
    ga4 = source_of_format("ga4_export")
    for name, spec in raw["ga4_events"].items():
        where = f"ga4_events.{name}"
        events.append(
            EventSpec(
                kind="ga4",
                source=ga4.name,
                name=name,
                version=_version(where, spec.get("version")),
                description=str(spec.get("description", "")).strip(),
                fields=_fields(
                    f"{where}.params",
                    spec.get("params"),
                    allowed_types=GA4_PARAM_TYPES,
                    pii_ok=ga4.pii_allowed,
                ),
            )
        )

    for name, spec in raw["events"].items():
        where = f"events.{name}"
        source = sources.get(spec.get("source"))
        if source is None or source.format != "contract_events":
            raise TrackingPlanError(f"{where}: source must be a contract_events source")
        events.append(
            EventSpec(
                kind="event",
                source=source.name,
                name=name,
                version=_version(where, spec.get("version")),
                description=str(spec.get("description", "")).strip(),
                fields=_fields(
                    f"{where}.properties",
                    spec.get("properties"),
                    allowed_types=FIELD_TYPES,
                    pii_ok=source.pii_allowed,
                ),
                consent_purpose=spec.get("consent_purpose"),
            )
        )

    ads = source_of_format("csv")
    for name, spec in raw["ads"].items():
        where = f"ads.{name}"
        events.append(
            EventSpec(
                kind="csv",
                source=ads.name,
                name=name,
                version=_version(where, spec.get("version")),
                description=str(spec.get("description", "")).strip(),
                fields=_fields(
                    f"{where}.columns",
                    spec.get("columns"),
                    allowed_types=FIELD_TYPES,
                    pii_ok=ads.pii_allowed,
                ),
            )
        )

    return TrackingPlan(
        plan_version=str(raw["plan_version"]),
        client=str(raw["client"]),
        owner=str(raw["owner"]),
        sources=sources,
        events=tuple(events),
    )


def load_plan(path: Path | None = None) -> TrackingPlan:
    path = path or config.tracking_dir() / "tracking_plan.yaml"
    with path.open(encoding="utf-8") as handle:
        return parse_plan(yaml.safe_load(handle))


@cache
def default_plan() -> TrackingPlan:
    return load_plan()


def load_utm_vocabulary(path: Path | None = None) -> dict[str, dict[str, str]]:
    """Return {field: {normalised variant or canonical value: canonical value}}."""
    path = path or config.tracking_dir() / "utm_vocabulary.yaml"
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    vocabulary: dict[str, dict[str, str]] = {}
    for field, canon_map in raw.items():
        lookup: dict[str, str] = {}
        for canonical, variants in canon_map.items():
            lookup[canonical] = canonical
            for variant in variants or []:
                lookup[str(variant).strip().lower()] = canonical
        vocabulary[field] = lookup
    return vocabulary
