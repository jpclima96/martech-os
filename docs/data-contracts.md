# L1 · Tracking plan and data contracts

> Article: *"Most stacks fail at the handoffs."* The first handoff is the one between the tools that
> emit data and the warehouse that receives it. This page explains how it is made explicit.

Decision record: [ADR 0005](adr/0005-data-contracts-hybrid-ga4.md) · generated reference:
[tracking-plan.md](tracking-plan.md).

## One source of truth, three artefacts

```
tracking/tracking_plan.yaml ──mos contracts generate──►  tracking/contracts/<source>/<event>/<version>.json
          (humans edit)                                  docs/tracking-plan.md
tracking/utm_vocabulary.yaml                             (both committed, both checked for drift in CI)
```

- **`tracking_plan.yaml`** is the only file people edit. It lists sources (system, format, owner),
  events, and every property with its type, requirement, enum/format, **PII flag** and the **consent
  purpose** it serves.
- **`contracts/`** holds JSON Schema (draft-07) files generated from the plan. **The committed files
  are the contracts in force.** The validator reads them, not the YAML, so what is reviewed in a pull
  request is exactly what is enforced.
- **`docs/tracking-plan.md`** is the human-readable reference, generated from the same plan.
- `mos contracts check` (run by `make lint` and CI) fails if the committed contracts or docs differ
  from what the plan would generate. The plan cannot quietly diverge from what is enforced.

The plan validates itself before anything is generated. Unknown types are rejected, versions must be
SchemaVer, and **a PII field in a GA4 event is a hard error**: GA4's terms forbid sending PII, and
the plan says so in code.

## Versioning: SchemaVer

Contracts are versioned `MODEL-REVISION-ADDITION` ([SchemaVer](https://docs.snowplow.io/docs/api-reference/iglu/common-architecture/schemaver/)),
and each version is its own file (`crm/lead_created/1-0-0.json`). Every event names the schema it
was produced against (`"schema": "crm/lead_created/1-0-0"`), so old data stays valid under the
contract it was written with.

| Change | Bump | Example |
|---|---|---|
| Breaks every historical record | **MODEL** `2-0-0` | rename `email` → `email_address` · change a type · make an optional field required |
| May break some historical records | **REVISION** `1-1-0` | narrow an enum · add a stricter format |
| Valid for all historical records | **ADDITION** `1-0-1` | add an optional property · widen an enum |

A new version is a new file next to the old one, never an edit in place.

## What a contract enforces

**Contract events** (CRM, email, billing) share one envelope:

```json
{"event_id": "…uuid…", "event": "lead_created", "event_time": "2025-10-03T13:44:10.123Z",
 "received_at": "…", "source": "crm", "schema": "crm/lead_created/1-0-0",
 "properties": { "lead_id": "L-000123", "email": "…", "consent_marketing": true, … }}
```

The envelope and the properties are both strict (`additionalProperties: false`): an undeclared field
is a contract break, not a silent extra column. Optional properties are nullable; required ones are
not.

**Ads CSV.** Each row is coerced to its declared column types first. A blank required cell, or
`clicks = "n/a"`, is rejected with a precise reason before schema validation.

## Why GA4 is contracted *on the export*

We don't own GA4's export schema: Google adds columns over time. So the GA4 contracts are
deliberately different:

- **The row is open** (`additionalProperties: true`). A new Google column is not a contract break.
- **What we *do* own is contracted:** the event name, and the `event_params` our tagging sends.
  - Required params must be present: `contains` on the param array, e.g. `generate_lead` must
    carry a `form_id` with an allowed value.
  - Every declared param must carry the right value type (`if key ∈ {…} then value.string_value`),
    so a `ga_session_id` that arrives as a string is caught.
- **`event_params` stay nested** (`STRUCT(key, value STRUCT(...))[]`) in `raw.ga4_events`, so the
  warehouse queries them with `UNNEST`, as on BigQuery:

```sql
select p.value.string_value as form_id, count(*) as leads
from raw.ga4_events, unnest(event_params) as t(p)
where event_name = 'generate_lead' and p.key = 'form_id'
group by 1;
```

The alternative was to flatten GA4 into contract events. It would have been cleaner for the
validator and would have hidden the real job: a measurement engineer works with the export as Google
ships it.

## Validation, quarantine and reconciliation (`mos collect`)

Every record lands in exactly one of two places:

- **`raw.<source>_events` / `raw.ads_daily_spend`.** Valid records, loaded **exactly as received**,
  plus lineage (`_source_file`, `_export_date` for GA4, `_loaded_at`). Raw is not normalised. Dirty
  UTMs and duplicate deliveries are still there, because cleaning them is L2's job and it must be
  testable.
- **`raw.quarantine`.** Invalid records, with source, file, line, a **classified reason**, the JSON
  path of the error, the message and the payload. Nothing is dropped silently.

| Reason | Meaning |
|---|---|
| `malformed_json` | the line isn't JSON |
| `unknown_event` | event name not in the tracking plan (e.g. a `page_veiw` typo) |
| `missing_required_field` / `missing_required_param` | a required property / GA4 param is absent |
| `wrong_type` | right field, wrong type |
| `invalid_format` / `invalid_value` / `out_of_range` | format, enum or bound violated |
| `undeclared_field` | a property the contract doesn't declare |

Two audit tables close the loop:

- **`raw._load_audit`.** `received = loaded + quarantined` per source; `mos collect` fails if it
  doesn't add up.
- **`raw._utm_audit`.** Every UTM value seen, classified against
  `utm_vocabulary.yaml` as `canonical`, `known_variant` (mappable: `fb` → `meta`), `unknown`
  (needs a human decision) or `missing`.

**Tested against the trap ledger.** The simulator records every defect it planted. The test suite
asserts that the quarantine, per source and reason, and the UTM audit, per field and status, match
it **exactly**. Catching "most" bad records doesn't pass.

The load is a full refresh and idempotent. Files are validated in parallel worker processes, and
results are merged in file order, so the output doesn't depend on the number of workers (also
tested). At `full` scale, 1.53 M records are validated and loaded in about 30 s on 4 cores.
