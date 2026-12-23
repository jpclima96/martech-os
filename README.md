# Martech OS

**An end-to-end, reproducible AI marketing stack in five layers — with incrementality measurement
built in.**

[![CI](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml/badge.svg)](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![dbt + DuckDB](https://img.shields.io/badge/dbt-DuckDB-orange)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

🇧🇷 [Leia em português](README.pt-BR.md)

> 🚧 **Built in public, one layer per pull request.** All five layers work end to end (Steps 0–5).
> The dashboard is next — see the [roadmap](docs/roadmap.md).

## Why this project

Adding AI to marketing doesn't fail inside the model — it fails at the handoffs. As
[*The AI Marketing Stack*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
puts it: *"Models are easy to rent. Clean inputs, reliable connections and clear rules are what you
actually have to build."*

Martech OS builds that stack for one concrete use case — **lead → qualification → nurture** — as a
small agency would run it for an SMB client, and answers the question every marketing team should ask
of its AI:

> **Did the AI-driven nurture actually cause more sales — or did it just target people who were going
> to buy anyway?**

Because the data is synthetic with a **planted causal effect**, the answer is checkable: the
measurement layer must recover the true effect within its confidence interval.

> **The answer:** yes. The nurture raised 60-day conversion by **+2.39 p.p.** (95% CI +1.38 to
> +3.39), about 300 extra customers a quarter, and the interval covers the true +2.81 p.p. A team
> without a holdout would have reported **+9.57 p.p.** for its top-score leads: four times too much.
> → [decision memo](docs/results.md)

![The naive report vs the incremental effect, with the true effect marked](docs/img/effect_naive_vs_incremental.png)

## The five layers

```mermaid
flowchart LR
    SIM["L0 · Simulated world<br/>planted truth + data-quality traps"] --> L1
    L1["L1 · Data collection<br/>tracking plan · contracts · consent"] --> L2["L2 · Customer record<br/>dbt · identity resolution"]
    L2 --> L3["L3 · Models<br/>lead score"]
    L3 --> L4["L4 · Activation<br/>reverse ETL · write-back rules"]
    L4 --> L5["L5 · Measurement<br/>pre-registered holdout"]
    L5 -. "feedback" .-> L1
    L5 -. "retraining data" .-> L3
```

| Layer | What it demonstrates | Status |
|---|---|---|
| **L0** Simulated world | Seeded B2B SaaS business, closed loop, potential outcomes with a planted heterogeneous effect, 20+ planted data-quality traps | ✅ Step 1 |
| **L1** Data collection | Tracking plan → versioned JSON Schema contracts, GA4 export shape, validation + quarantine reconciled against the trap ledger, UTM audit | ✅ Step 1 |
| **L2** Customer record | dbt layering, incremental GA4 with a lookback window, identity graph, enforced model contracts, unit tests, system-of-record matrix | ✅ Step 2 |
| **L3** Models | Lead propensity on point-in-time dbt features (time-travel leakage test), temporal validation, calibration, challenger, reason codes, model card | ✅ Step 3 |
| **L4** Activation | Stratified, auditable randomisation; reverse ETL to a CRM and ESP under write-back rules (dedicated fields, logged/idempotent/reversible batches, consent gate); the world reacts to what reached the ESP | ✅ Step 4 |
| **L5** Measurement ⭐ | Pre-registered analysis: SRM and balance, stratified estimate, Lin/HC2 adjustment, effect by decile behind a heterogeneity gate, naive vs. incremental, targeting policy and retraining set, decision memo, truth recovery | ✅ Step 5 |

Every pitfall the article lists — models before clean data, scores nobody uses, overwriting the CRM,
measuring without a holdout — is demonstrated and guarded against.
[How each one is handled →](docs/architecture.md#the-articles-pitfalls-and-where-they-are-handled)

## What it does

`make demo` at full scale (≈ 2–3 min on a laptop) closes the loop, measures it, and ends with a
**scorecard against the planted truth**:

```text
✓ L0 simulate   60,000 leads (15,000 in the launch cohort) · 1,527,708 records in 481 files · 9,432 malformed planted
✓ L1 collect    1,527,708 received · 1,518,276 loaded · 9,432 quarantined · 101,091 UTM values outside the vocabulary
✓ L2 transform  dbt build passed (24 models, 2 seeds, 84 tests, 2 unit tests) · 59,683 contacts from 62,493 lead records
✓ L3 score      logistic v1 · validation AUC 0.736 (challenger 0.729 · rule 0.660) · Brier 0.0604 · top-decile lift 3.1×
✓ L4 activate   12,532 eligible → 8,772 AI nurture / 3,760 holdout (stratified by score decile) · CRM ai_* fields only
  ↳ the loop closes: the world responds to what L4 did
  ✓ L0 respond  8,770 launch leads found on the ESP's ai_nurture list · 43,300 nurture emails · 1,243 subscriptions
  ✓ L1 collect · ✓ L2 transform   outcomes of the launch cohort loaded
✓ L5 measure    SRM ok (p = 0.99) · effect +2.39 p.p. [+1.38, +3.39] (stratified) · naive +2.73 p.p. · gradient by decile: no (Q p = 0.27) → nurture everyone eligible

Scorecard — the stack vs the planted truth (evaluation only)
  ✓ quarantine = trap ledger          15/15 malformation classes caught exactly
  ✓ duplicate deliveries removed      3,894 / 3,894 planted
  ✓ late GA4 rows kept                22,049 / 22,049 planted (incremental lookback window)
  ✓ bot sessions filtered             precision 100.0% · recall 100.0%
  ✓ identity: lead records → person   precision 100.0% · recall 100.0% (2,810 same-person pairs)
  ✓ subscriptions → right contact     99.5% vs 74.6% with a naive email join
  ✓ conversion label vs truth (Y0)    44,753 / 44,759 history leads (6 hidden by a quarantined subscription)
  · acquisition channel vs truth      87.7% — no analytics consent, stripped UTMs
  · out-of-time AUC (launch cohort)   0.716 vs 0.736 in validation · ceiling 0.839 (the true p0)
  · propensity ≠ uplift               true uplift by score decile: 2.5 3.1 3.2 3.2 3.1 2.9 2.8 2.6 2.3 2.1 p.p.
  ✓ consent gate                      0 of 8,772 leads on the nurture list lack true marketing consent
  ✓ randomisation (SRM)               30.0% holdout, exact in every decile · χ² p = 0.99
  ✓ balance on the true baseline      d = −0.009 between arms
  ✓ write-back rules                  every sync batch left the sales-owned CRM fields unchanged
  · true effect to recover (L5)       SATE +2.81 p.p. on the 12,532 randomised leads
  ✓ 95% CI covers the true effect     +2.39 p.p. [+1.38, +3.39] vs SATE +2.81 p.p. (error −0.8 SE)
  · variance reduction                SE 1.9% smaller than a plain difference: the score already carries the covariates
  · effect by decile vs true uplift   10/10 decile CIs cover the true uplift (flat: 2.1–3.2 p.p.)
  ✓ recommended policy vs top of score  true incremental conversions: everyone 349 · top 1–3 113 · selected 244
```

- **A business with a known answer.** *CaixaFlow* (fictional B2B SaaS for SMBs) generates a year of
  GA4 exports, CRM/email/billing webhooks and ad spend. AI nurture has a **planted effect of +2.7
  p.p.**, near zero for leads who would buy anyway. → [simulator](docs/simulator.md)
- **Closed loop.** The stack scores and randomises launch leads *before* their outcome exists; the
  world only then reveals the outcome of the assigned arm.
- **Contracts, not hope.** A YAML tracking plan generates versioned JSON Schema contracts (SchemaVer).
  GA4 is contracted on its BigQuery export shape, with `event_params` still nested for `UNNEST`.
  CI fails on drift. → [data contracts](docs/data-contracts.md) · [tracking plan](docs/tracking-plan.md)
- **The trap ledger is the test oracle.** Every defect the simulator plants is counted. The
  quarantine must match it *exactly*, per source and reason, and `received = loaded + quarantined`.
- **One governed profile per person.** dbt on DuckDB: staging → an identity graph in SQL
  (minimum-label propagation, convergence tested) → marts with **enforced contracts** and one owner
  per field. B2B billing is matched to the account, not to an email. → [identity
  resolution](docs/identity-resolution.md) · [system of record](docs/system-of-record.md) ·
  [warehouse](warehouse/README.md)
- **A score that knows its limits.** Features are cut at each lead's decision moment in dbt, and a
  time-travel test proves no feature sees the future. A calibrated logistic model beats a boosted
  challenger and the hand-raiser rule on a later period — and the scorecard shows the catch: the
  true uplift peaks in the middle deciles, not at the top. → [model card](docs/model-card.md)
- **Activation that sales can trust, and a loop that really closes.** Every eligible lead is
  randomised 70/30 within its score decile, by a salted hash anyone can recompute. Scores reach the
  CRM through dedicated fields only, in logged, idempotent, reversible batches, and the ESP list
  sits behind a consent gate. The world then reacts to what reached the ESP, not to what the stack
  intended, and the outcomes come back through L1 and L2. → [activation](docs/activation.md) ·
  [experiment design](docs/experiment-design.md)
- **Measurement that would survive a review.** L5 runs the pre-registered plan in its order. A
  sample-ratio mismatch stops it. The primary estimate is stratified like the design, and the
  regression adjustment is reported next to it, not instead. Decile effects are tested for a
  gradient before anyone targets on them, which stops a winner's-curse selection that promised 287
  conversions and would have delivered 244. The memo recommends; a human changes the rules.
  → [results](docs/results.md) ·
  [ADR 0010](docs/adr/0010-stratified-primary-lin-adjustment-heterogeneity-gate.md)

## Quickstart

Requires Python 3.11+. No accounts, no credentials, no cloud bill.

```bash
make setup   # create .venv and install
make demo    # run the full pipeline, layer by layer
make test    # run the test suite
```

```text
$ mos status          # what each layer does and which step delivers it
$ mos demo            # simulate → collect → transform → score → activate → measure
$ make dbt            # build the warehouse (dbt on DuckDB) on its own
$ mos measure         # L5 only: the pre-registered analysis → data/reports/
$ mos scorecard       # grade L1–L5 against the simulator's planted truth
$ mos activate --dry-run           # what a sync would change, without writing
$ mos activate --rollback B0001-crm   # undo a sync batch
$ make docs           # dbt docs site: lineage, contracts, owners
```

## Repository map

```
src/martech_os/   the mos CLI and one Python module per layer (each with its own README)
tracking/         L1 — tracking plan, UTM vocabulary, generated JSON Schema contracts
warehouse/dbt/    L2 — the dbt project (DuckDB locally, BigQuery target sketched)
app/              dashboard (Step 6)
docs/             architecture, decision records (ADRs), roadmap
tests/            test suite (also run in CI)
```

## Documentation

- [Architecture](docs/architecture.md) — the loop, the module map, the anchor use case end to end
- [Simulated world](docs/simulator.md) — causal model, timeline, calibration, trap catalogue
- [Data contracts](docs/data-contracts.md) — tracking plan, SchemaVer, GA4 on the export, quarantine
- [Warehouse](warehouse/README.md) · [identity resolution](docs/identity-resolution.md) ·
  [system of record](docs/system-of-record.md) — the dbt customer record and how it is graded
- Decision records: [local-first stack](docs/adr/0001-local-first-stack.md) ·
  [synthetic data with planted truth](docs/adr/0002-synthetic-data-planted-truth.md) ·
  [measurement as the showcase](docs/adr/0003-measurement-showcase.md) ·
  [closed-loop simulation](docs/adr/0004-closed-loop-simulation.md) ·
  [data contracts + GA4 export](docs/adr/0005-data-contracts-hybrid-ga4.md) ·
  [deterministic identity graph](docs/adr/0006-deterministic-identity-graph.md) ·
  [incremental GA4 with lookback](docs/adr/0007-incremental-ga4-with-lookback.md) ·
  [calibrated logistic on point-in-time features](docs/adr/0008-calibrated-logistic-point-in-time-features.md) ·
  [the world reacts to the destination](docs/adr/0009-world-reacts-to-the-destination.md) ·
  [stratified estimate, Lin adjustment, heterogeneity gate](docs/adr/0010-stratified-primary-lin-adjustment-heterogeneity-gate.md)
- [Model card](docs/model-card.md) — the lead score: data, validation, calibration, limits, monitoring
- [Activation](docs/activation.md) · [experiment design (pre-registration)](docs/experiment-design.md)
  — randomisation, write-back rules, rollback, consent gate
- [Results (decision memo)](docs/results.md) — the effect, the naive numbers, who it helps, what to
  target next quarter, limits
- [Roadmap](docs/roadmap.md)

## Credits

Layer model and pitfalls from
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026). All data in this repository is synthetic.

## License

[MIT](LICENSE) © João Lima
