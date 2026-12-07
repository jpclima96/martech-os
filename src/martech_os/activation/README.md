# L4 · Activation

> Article: *"Put model output into channels and workflows."* Treat the write-back as *"a controlled
> interface."*

**In this project**
- **Randomisation.** Eligible launch leads (with marketing consent) are split 70 / 30 into AI
  nurture or holdout. The split is stratified by score decile, and deterministic from
  `sha256(salt:lead_id)`.
- **Reverse ETL** into a simulated CRM and ESP (`data/destinations.duckdb`), governed by
  [`rules.yaml`](rules.yaml):
  - **dedicated fields only** (`ai_lead_score`, `ai_score_decile`, `ai_score_reasons`,
    `ai_scored_at`, `ai_nurture_arm`, `ai_model_version`). Writing any other field raises an
    error, and a fingerprint proves sales fields never change;
  - every batch is **logged** (before → after per field), **idempotent**, and **reversible**
    (`mos activate --rollback <batch>`); a **dry run** is available too;
  - a **consent gate** re-checks consent before anyone joins the nurture list, and drops leads who
    unsubscribed.
- Then **the world responds** to what reached the ESP, and the outcomes flow back through L1 and L2.

| Module | Role |
|---|---|
| `rules.yaml` | experiment (holdout share, stratification, salt) and write-back rules per destination |
| `assign.py` | stratified, deterministic assignment → `activation.assignments` |
| `sync.py` | diff, allowlist, consent gate, batches, log, rollback |
| `__init__.py` | `run()` — assign and sync |

**Inputs → outputs:** `ml.lead_scores` + `fct_leads` → `activation.*` (assignments, batches,
log) + CRM fields + the ESP's `ai_nurture` list.

**Pitfalls it guards against:** overwriting the CRM; no owner for the handoffs; measuring without
a holdout.

**Status:** ✅ Step 4. Full write-up: [docs/activation.md](../../../docs/activation.md) ·
[experiment design](../../../docs/experiment-design.md).
