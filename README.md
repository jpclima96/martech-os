# Martech OS

**An end-to-end, reproducible AI marketing stack in five layers — with incrementality measurement
built in.**

[![CI](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml/badge.svg)](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![dbt + DuckDB](https://img.shields.io/badge/dbt-DuckDB-orange)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

🇧🇷 [Leia em português](README.pt-BR.md)

> 🚧 **Built in public, one layer per pull request.** Step 0 (foundation) is done; the layers land in
> order — see the [roadmap](docs/roadmap.md).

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
| **L0** Simulated world | Seeded SMB business, planted causal effect, planted data-quality traps | ⏳ Step 1 |
| **L1** Data collection | Tracking plan, data contracts (JSON Schema), validation + quarantine, consent, UTM governance | ⏳ Step 1 |
| **L2** Customer record | dbt layering, identity resolution, model contracts, tests, system-of-record matrix | ⏳ Step 2 |
| **L3** Models | Lead propensity with temporal validation, calibration and a model card | ⏳ Step 3 |
| **L4** Activation | Reverse ETL with dedicated fields, logged/reversible batches, consent gate, holdout | ⏳ Step 4 |
| **L5** Measurement ⭐ | Pre-registration, power, naive vs. incremental, CUPED, CATE, truth recovery | ⏳ Step 5 |

Every pitfall the article lists — models before clean data, scores nobody uses, overwriting the CRM,
measuring without a holdout — is demonstrated and guarded against.
[How each one is handled →](docs/architecture.md#the-articles-pitfalls-and-where-they-are-handled)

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
```

## Repository map

```
src/martech_os/   the mos CLI and one Python module per layer (each with its own README)
warehouse/dbt/    L2 — the dbt project (DuckDB locally, BigQuery target sketched)
app/              dashboard (Step 6)
docs/             architecture, decision records (ADRs), roadmap
tests/            test suite (also run in CI)
```

## Documentation

- [Architecture](docs/architecture.md) — the loop, the module map, the anchor use case end to end
- Decision records: [local-first stack](docs/adr/0001-local-first-stack.md) ·
  [synthetic data with planted truth](docs/adr/0002-synthetic-data-planted-truth.md) ·
  [measurement as the showcase](docs/adr/0003-measurement-showcase.md)
- [Roadmap](docs/roadmap.md)

## Credits

Layer model and pitfalls from
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026). All data in this repository is synthetic.

## License

[MIT](LICENSE) © João Lima
