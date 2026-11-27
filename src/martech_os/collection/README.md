# L1 · Data collection

> Article: *"Capture events and records from every touchpoint."* Consent belongs here too.

**In this project**
- A **tracking plan** ([`tracking/tracking_plan.yaml`](../../../tracking/tracking_plan.yaml)) lists
  every source and event, and every property with its type, requirement, owner, PII flag and the
  consent purpose it serves.
- **Data contracts** are generated from it as JSON Schema (draft-07, SchemaVer) and committed to
  [`tracking/contracts/`](../../../tracking/contracts). CI fails on drift (`mos contracts check`).
- **GA4 is contracted on its BigQuery export shape**, with `event_params` kept nested, so the warehouse
  `UNNEST`s it as on BigQuery.
- **Validation with quarantine.** Records that break their contract go to `raw.quarantine` with a
  classified reason. Nothing is silently dropped or silently loaded, and every load proves
  `received = loaded + quarantined`.
- A **UTM audit** checks values against a controlled vocabulary
  ([`utm_vocabulary.yaml`](../../../tracking/utm_vocabulary.yaml)). Normalising them is L2's job;
  raw stays raw.

| Module | Role |
|---|---|
| `plan.py` | loads and validates the tracking plan itself |
| `contracts.py` | generates contracts + `docs/tracking-plan.md`, checks drift |
| `validate.py` | compiled validators (`fastjsonschema`), failure → reason classification |
| `load.py` | parallel validation, raw load into DuckDB, quarantine and audit tables |

**Inputs → outputs:** `data/landing/` → `raw.ga4_events`, `raw.{crm,email,billing}_events`,
`raw.ads_daily_spend`, `raw.quarantine`, `raw._load_audit`, `raw._utm_audit`.

**Pitfall it guards against:** skipping governance. Consent is captured *with* the event, because
every downstream layer must know what it may use.

**Status:** ✅ Step 1. Full write-up: [docs/data-contracts.md](../../../docs/data-contracts.md).
