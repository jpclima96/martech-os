# Architecture

Martech OS implements the five-layer model from
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026) for one concrete use case — **lead → qualification → nurture** — in the setting of a
small agency running the stack for an SMB client.

> *"Models are easy to rent. Clean inputs, reliable connections and clear rules are what you actually
> have to build."* — the article. This project puts its effort exactly there.

## The loop

```mermaid
flowchart LR
    SIM["L0 · Simulated world<br/>SMB business, planted truth,<br/>planted data-quality traps"]

    subgraph STACK["AI marketing stack"]
        direction LR
        L1["L1 · Data collection<br/>tracking plan · contracts<br/>consent · quarantine"]
        L2["L2 · Customer record<br/>dbt on DuckDB<br/>identity resolution"]
        L3["L3 · Models<br/>lead propensity score"]
        L4["L4 · Activation<br/>reverse ETL<br/>write-back rules"]
        L5["L5 · Measurement<br/>pre-registered holdout<br/>incrementality"]
        L1 --> L2 --> L3 --> L4 --> L5
    end

    SIM -- "phase 1: history +<br/>launch leads to day 7" --> L1
    L4 -- "ESP nurture list<br/>(what reached the tool)" --> SIM
    SIM -- "phase 2: outcome of<br/>the assigned arm" --> L1
    L5 -. "outcomes" .-> L1
    L5 -. "retraining data" .-> L3
    SIM -. "ground truth<br/>(evaluation only)" .-> L5
```

Layer 5 is not the end: its output flows back into layers 1 and 3, as in the article.

The simulated world is a **closed loop**. It emits each launch lead's behaviour only up to the
decision moment. L3 scores, L4 randomises, and only then does the world reveal the outcome of the
arm each lead was assigned. The stack decides before the outcome exists, as in production.
([ADR 0004](adr/0004-closed-loop-simulation.md), [simulator](simulator.md))

## Module map

| Layer | Article job | Code | CLI |
|---|---|---|---|
| L0 Simulated world | — (the business itself) | [`src/martech_os/simulator`](../src/martech_os/simulator) | `mos simulate` |
| L1 Data collection | Capture events and records from every touchpoint | [`src/martech_os/collection`](../src/martech_os/collection) + [`tracking/`](../tracking) | `mos collect` · `mos contracts generate\|check` |
| L2 Customer record | Unify and govern one profile per person | [`warehouse/dbt`](../warehouse) | `mos transform` / `make dbt` · `mos scorecard` |
| L3 Models | Predict, classify and generate | [`src/martech_os/scoring`](../src/martech_os/scoring) · features in [`fct_lead_features`](../warehouse/dbt/models/marts/fct_lead_features.sql) | `mos score` |
| L4 Activation | Put model output into channels and workflows | [`src/martech_os/activation`](../src/martech_os/activation) · [rules](../src/martech_os/activation/rules.yaml) | `mos activate [--dry-run] [--rollback]` · `mos respond` |
| L5 Measurement | Judge what worked and feed it back | [`src/martech_os/measurement`](../src/martech_os/measurement) | `mos measure` |

`mos demo` (or `make demo`) runs every layer in order and stops at the first failure.
The layer registry in `src/martech_os/layers.py` is the single source of truth for this table.

## Where the data lives

| Path | Written by | Read by |
|---|---|---|
| `tracking/` (committed) | humans (`tracking_plan.yaml`, `utm_vocabulary.yaml`) → `mos contracts generate` (`contracts/`) | L0 (to emit valid data), L1 (to validate) |
| `data/landing/` | L0 — source exports, as the tools would deliver them | L1 |
| `data/warehouse.duckdb` | L1 (`raw` schema), L2 (dbt models), L3–L4, L5 (`measurement` schema) | L2–L5, dashboard |
| `data/destinations.duckdb` | L4 (reverse ETL): CRM `ai_*` fields, ESP `ai_nurture` list | L0 phase 2 (the world reacts to the list), scorecard |
| `data/truth.duckdb` + `data/truth_deferred/` | L0 only (phase 1; phase 2 records what it realised) | L0 and the measurement layer's evaluation only — the scorecard and the memo charts' reference line; the analysis itself never (architecture tests) |
| `data/reports/` | L5 — the decision memo and its charts | people ([committed full-scale copy](results.md)) |

## The anchor use case, end to end

Adapted from the article's own walk-through ("the model is one step in seven"):

| # | Step | Layer | What happens here |
|---|---|---|---|
| 1 | Collect | L1 | Form fills, page views, email events and ad costs arrive with consent flags and UTMs, validated against data contracts. |
| 2 | Resolve | L2 | Events are matched to one person (normalised email/phone → identity graph); consent attaches to the profile. |
| 3 | Score | L3 | A calibrated propensity model reads behaviour *before the decision moment* (point-in-time dbt features) and writes a score, decile and reason codes per lead to `ml.lead_scores` ([model card](model-card.md)). |
| 4 | Sync | L3 → L4 | Scores are written to dedicated CRM fields and to the email tool, under write-back rules. |
| 5 | Act | L4 | Eligible, consented leads get the AI nurture sequence; a randomised holdout gets the standard path. |
| 6 | Measure | L5 | Conversion of treated vs. holdout leads, against a pre-registered analysis plan: checks, stratified estimate, effect by decile, the naive numbers beside it ([results](results.md)). |
| 7 | Feed back | L5 → L3/L4 | A versioned targeting recommendation for L4 (applied after human sign-off), and a retraining set that flags which outcomes may stand for "untreated". |

## Design principles

1. **Ground truth is quarantined.** The simulator writes the planted causal effect to a separate area.
   Only the L5 *evaluation* step may read it — the pipeline itself must discover the effect the way a
   real team would. ([ADR 0002](adr/0002-synthetic-data-planted-truth.md))
2. **Contracts at every handoff.** The article: *"Most stacks fail at the handoffs."* Each boundary
   (simulator → L1, L1 → L2, L3 → L4) has an explicit contract and a test.
3. **Everything regenerable.** Data lives in `data/` (git-ignored); `make demo` rebuilds it from a
   seed. No credentials, no cloud bill. ([ADR 0001](adr/0001-local-first-stack.md))
4. **Measurement decides.** No result is reported without its holdout comparison and confidence
   interval. ([ADR 0003](adr/0003-measurement-showcase.md))

## The article's pitfalls, and where they are handled

| Pitfall (article) | Handled in |
|---|---|
| Buying models before fixing data | L2 — identity resolution and tests gate the model inputs |
| No owner for the handoffs | Contracts + owners in the tracking plan and the system-of-record matrix |
| Scores nobody uses | L4 — every score maps to a routing decision |
| Overwriting the CRM | L4 — dedicated fields, logged batches, rollback |
| Measuring without a holdout | L5 — pre-registered holdout, naive vs. incremental side by side |
| Ignoring partial access | L2 — documented data coverage per source |
| Tool sprawl | One stack, one repo, one command |
| Skipping governance | L1 — consent captured with every event; L4 consent gate |

## Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.11 |
| Warehouse | DuckDB (local), BigQuery target sketched in `warehouse/dbt/profiles.yml` |
| Transformation | dbt (dbt-duckdb) |
| Modelling / stats | scikit-learn, statsmodels, SciPy |
| Contracts | JSON Schema (draft-07, SchemaVer) generated from a YAML tracking plan; `fastjsonschema` ([data contracts](data-contracts.md)) |
| Dashboard | Streamlit (Step 6) |
| CI | GitHub Actions: ruff, sqlfluff, pytest, full pipeline run, dbt build |
