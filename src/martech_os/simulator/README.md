# L0 · Simulated world

> Not one of the article's five layers — it is the *business* the stack is built for.

**Why it exists.** A portfolio project has no real customer data, and real data would hide the one
thing a measurement project must prove: that the method recovers the truth. The simulator generates
**CaixaFlow**, a fictional B2B SaaS for SMBs, where the causal effect of AI nurture is **known in
advance**.

**What it generates** (`mos simulate [--scale full|small|tiny] [--seed N]`)
- A year of leads from six channels, each with a latent *intent* that drives behaviour and conversion.
- Exports as the tools would deliver them, into `data/landing/`: GA4 → BigQuery daily exports, CRM /
  email / billing webhooks (contract events), ad-spend CSVs, plus a sha256 manifest.
- **Potential outcomes** `Y0`, `Y1` for every launch lead, with a heterogeneous, bell-shaped uplift
  (≈0 for leads who would buy anyway). They are stored in `data/truth.duckdb`, which only the L5
  evaluation may read.
- **Planted data-quality traps**, each counted in a trap ledger: malformed records, dirty UTMs,
  missing consent, duplicate and late deliveries, split identities, bots.

**Closed loop.** Phase 1 (`run`) stops each launch lead at its decision moment (day 7). Phase 2
(`respond.py`, Step 4) reveals the outcome of the arm L4 actually assigned.

| Module | Role |
|---|---|
| `params.py` | every number that shapes the world, with its rationale; scales |
| `world.py` | population, channels, causal model, potential outcomes |
| `sources.py` | web journeys (GA4 hits), CRM / email / billing events, ad spend |
| `traps.py` | plans the malformed records and delivery traps; the ledger |
| `landing.py` | renders and writes the export files + manifest |
| `truth.py` | writes the ground truth (outcomes, identity map, ledger) |
| `respond.py` | phase-2 interface (Step 4) |

**Pitfall it guards against:** clean demo data that hides real-world problems.

**Status:** ✅ Step 1. Full write-up: [docs/simulator.md](../../../docs/simulator.md).
