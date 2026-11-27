# ADR 0005 — Data contracts from a tracking plan; GA4 contracted on its export

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
L1 must show the governance half of analytics engineering: what each tool is allowed to send, who
owns it, and what happens when it breaks the rule. The sources are of different kinds. Some send
events we design (CRM, email, billing webhooks), one is an export whose schema Google owns (GA4 →
BigQuery), and one is a CSV (ad spend).

## Decision
1. **A YAML tracking plan is the single source of truth.** JSON Schema contracts (draft-07) and a
   markdown reference are *generated* from it and **committed**. The committed contracts are what the
   validator enforces, and CI fails on drift (`mos contracts check`).
2. **SchemaVer**, one file per version. Events name the schema they were produced against, so
   history stays valid under the contract it was written with.
3. **Hybrid formats, contracted to match what we own:**
   - contract events (CRM, email, billing): a strict envelope and strict properties;
   - GA4: the export row shape with **nested `event_params` kept as-is**. The row is open (Google
     may add columns), while our event names, required params and param value types are strict;
   - ads: CSV rows coerced to declared types, then validated.
4. **Validate, quarantine, reconcile.** Invalid records go to `raw.quarantine` with a classified
   reason, and every load proves `received = loaded + quarantined`. Raw is loaded unnormalised.
5. **PII and consent are declared in the plan.** A PII property on a GA4 event fails plan
   validation. Each event declares the consent purpose it serves.

## Consequences
- What is enforced is reviewable in a pull request, as a diff of committed contract files.
- The GA4 work looks like real GA4 work (`UNNEST(event_params)`, consent mode, late rows in daily
  exports), and the same SQL ports to BigQuery.
- JSON Schema's `if/then` and `contains` on the GA4 param array are expensive in a Python validator.
  Params that share a value type are grouped under one `if`, and files are validated in parallel,
  so 1.5 M records validate in about 30 s.

## Alternatives considered
- **Hand-written JSON Schemas.** No single source of truth: the docs and the contracts drift.
- **Pydantic models as contracts.** Pleasant in Python, but language-bound. JSON Schema is what
  event pipelines (Snowplow, Segment Protocols, schema registries) actually exchange.
- **Flatten GA4 into contract events.** A simpler validator, but it hides the export shape that
  measurement roles work with every day.
- **dbt source tests only.** They catch problems after the load, with no quarantine and no
  per-record reason. dbt tests come in L2, *in addition*.
