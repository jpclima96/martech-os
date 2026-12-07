# ADR 0009 — The world reacts to the destination, not to the intent; deterministic stratified assignment

- **Status:** Accepted
- **Date:** 2026-12-07

## Context
Step 4 closes the loop. L4 decides who gets the AI nurture; the simulated world must then reveal the
outcome of what was decided. Two questions decide whether the result is credible:
- **what does the world react to?**
- **how is the assignment made?**

## Decision
1. **The world reacts to what reached the destination.**
   - The response phase reads the ESP's `ai_nurture` list, not `activation.assignments`.
   - If the sync failed, the consent gate blocked a lead, or a rollback emptied the list, the world
     sees that, as a real market would.
   - A test removes a lead from the list and checks the world treats it as control.
2. **The world is generated once.**
   - Phase 1 generates every lead's full 60-day behaviour and *defers* what happens after a launch
     lead's decision moment. Phase 2 publishes it unchanged, plus the nurture emails and the
     subscriptions the arm causes (Y1 if treated, Y0 otherwise).
   - Nothing is redrawn after the stack decides, so the stack's decision is the only thing that
     changes the outcome.
3. **Deterministic, stratified assignment.**
   - Within each score decile, order by `sha256(salt:lead_id)` and send the first 30% to the
     holdout.
   - It is reproducible by an auditor with the salt and exactly balanced per decile. It is random
     with respect to the lead, since nobody chooses their lead id.
4. **Outcomes are observed only once delivered.**
   - The landing zone carries a manifest per delivery (decision, then response), and L1 loads
     them.
   - A launch lead's `converted_60d` stays null until the response delivery is loaded. A dbt
     singular test fails if it is not.

## Consequences
- The measurement target is exact: the SATE on the randomised leads (+2.81 p.p. at full scale) is
  known before L5 runs.
- The pipeline runs two passes: L4 → respond → L1 → L2. The demo prints the second pass as the
  loop closing. Scores are not recomputed, because they belong to the decision moment.
- Generating the deferred activity in phase 1 changed how random numbers are consumed, so the
  world, and every published number, shifted slightly once more.

## Alternatives considered
- **React to `activation.assignments`.** Simpler, but it would hide every activation failure from
  the measurement.
- **Random draws at assignment time (`numpy` with a seed).** Reproducible only with the exact code
  and order. A salted hash of the id is reproducible from the id alone.
- **Simulate post-decision behaviour in phase 2.** That would redraw the world after the decision
  and blur what the decision caused.
