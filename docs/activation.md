# L4 · Activation — randomise, then write back under rules

> Article: *"Put model output into channels and workflows."* Treat the write-back as *"a controlled
> interface"*, because *"overwriting the CRM"* is how stacks lose the trust of sales.

Code: [`src/martech_os/activation`](../src/martech_os/activation) · rules:
[`rules.yaml`](../src/martech_os/activation/rules.yaml) · decision record:
[ADR 0009](adr/0009-world-reacts-to-the-destination.md) · experiment:
[experiment design](experiment-design.md).

## What happens at each lead's decision moment

```mermaid
flowchart LR
    S["ml.lead_scores<br/>score · decile · reasons"] --> A
    E["fct_leads<br/>eligibility (consent)"] --> A
    A["assign<br/>stratified by decile<br/>sha256(salt:lead_id)"] --> T["activation.assignments"]
    T --> C["CRM · crm.leads<br/>ai_* fields only"]
    T --> G{"consent gate<br/>(re-checked at send)"}
    G -- treatment --> L["ESP · ai_nurture list"]
    L --> W["the world responds<br/>(simulator phase 2)"]
```

1. **Assign.** Every launch lead with marketing consent (and no unsubscribe before the decision)
   is randomised: within its score decile, leads are ordered by `sha256(salt:lead_id)` and the first
   30% go to the holdout. Leads without consent are recorded as `not_eligible` and never randomised.
2. **Sync to the CRM.** Six dedicated fields per lead: `ai_lead_score`, `ai_score_decile`,
   `ai_score_reasons`, `ai_scored_at`, `ai_nurture_arm`, `ai_model_version`. Sales-owned fields
   (owner, lifecycle stage, notes, email, company) are never written.
3. **Sync to the ESP.** Treatment leads are added to the `ai_nurture` list, but only after the
   **consent gate** checks consent again against the customer record at send time.
4. **The world responds** to what reached the ESP list (not to the intent), and the outcomes
   arrive in a later delivery ([simulator](simulator.md#the-timeline-a-closed-loop)).

## Write-back rules

| Rule | How it is enforced | Proven by |
|---|---|---|
| Only dedicated fields | `check_writable()` raises `WriteBackViolation` before anything is sent | `test_the_stack_cannot_write_fields_it_does_not_own` |
| Sales fields never change | fingerprint of every protected field before and after each batch, stored in `activation.sync_batches` | scorecard "write-back rules" + test |
| Diff, then write | only values that differ are written | a re-sync right after a sync changes nothing |
| Every change logged | `activation.sync_log`: batch, record, field, before, after | — |
| Reversible | `mos activate --rollback <batch_id>` writes every `before` back, as a new logged batch; a batch can't be rolled back twice | `test_rollback_restores_the_previous_state` |
| Consent gate | re-checked at send time; blocked leads are logged as `consent_gate: blocked`; unsubscribes are removed on the next sync | consent-gate test + scorecard |
| Dry run | `mos activate --dry-run` computes the diff and writes nothing | — |

## Ownership (who may write what)

| System | Object | Owner | The stack may |
|---|---|---|---|
| CRM | `leads` — email, company, owner, lifecycle stage, notes | sales-ops | read only |
| CRM | `leads` — `ai_*` fields | the stack | write (allowlist) |
| ESP | `ai_nurture` list membership | lifecycle-marketing, delegated to the stack | add treatment leads that pass the gate; remove the ones that no longer pass |
| Warehouse | `activation.*` | the stack | write (assignments, batches, log) |

## Results at full scale (seed 42)

From `make demo`:

| | |
|---|---|
| Launch leads scored | 14,910 |
| Eligible and randomised | 12,532: **8,772 AI nurture / 3,760 holdout** (30.0%, exact in every decile) |
| Not eligible (no consent) | 2,378, standard path |
| CRM | 14,910 leads updated, `ai_*` fields only, both batches leave every sales field unchanged |
| ESP | +8,772 on `ai_nurture`, 0 blocked at send time |
| Graded by `mos scorecard` | consent gate 0 / 8,772 · SRM χ² p = 0.99 · balance on the true baseline d = −0.009 |

After the world responds, a re-sync removes from the list the nurtured leads who unsubscribed, and
nothing else. A sync right after that changes nothing.

**An edge case from quarantine.** Two contacts whose *first* form broke its contract are known to
the stack only by their second form, which falls in the launch period. So the stack treats them as
launch leads. The truth knows they are history leads, and the world does not count them as
experiment units. It is a small, honest consequence of never loading invalid records.
