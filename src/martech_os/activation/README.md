# L4 · Activation

> Article: *"Put model output into channels and workflows."* Treat the write-back as *"a controlled
> interface."*

**In this project (Step 4)** — a reverse-ETL sync from the warehouse into a simulated CRM and email
tool, governed by explicit **write-back rules**:
- writes only to **dedicated fields** (`ai_lead_score`, `ai_score_reason`, `ai_scored_at`), never to
  sales-owned ones;
- every batch is **logged**, **idempotent** and **reversible** (`mos activate --rollback <batch>`);
- **consent gate**: no nurture without marketing consent;
- **holdout respected**: leads randomised to control never receive the AI nurture.

**Inputs → outputs:** scores → CRM field updates, sales tasks, nurture enrolments + a sync log.

**Pitfalls it guards against:** overwriting the CRM; no owner for the handoffs.

**Status:** planned — Step 4.
