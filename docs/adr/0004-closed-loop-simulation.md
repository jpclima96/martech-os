# ADR 0004 — A closed-loop simulation with potential outcomes

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
[ADR 0002](0002-synthetic-data-planted-truth.md) chose synthetic data with a planted truth. That
leaves open *how* the truth is planted, and the choice decides whether the measurement result means
anything.

The simple approach generates the whole year, outcomes included, before the stack runs. The stack
then "assigns" treatment after the fact, and the assignment doesn't change what happened. The
measurement would be reading a table, not estimating an effect. A sharp reviewer would see it at
once.

## Decision
1. **Two phases.** Phase 1 emits the history period (months 1–9) in full and, for the launch cohort
   (months 10–12), only each lead's first 7 days. L3 scores and L4 randomises at that decision
   moment. Phase 2 (`simulator.respond`) then emits the outcome of the arm each lead was actually
   assigned.
2. **Potential outcomes with common random numbers.** Each lead has one uniform draw `U`, and
   `Y0 = U < p0`, `Y1 = U < p0 + τ`. Both are stored, so the true effect on the exact sample that
   was randomised is known, not only its expectation. Treatment is monotone: it never hurts.
3. **Heterogeneous, bell-shaped uplift** in latent intent. Leads who would buy anyway gain almost
   nothing, so a propensity-ranked targeting rule is visibly not an uplift-ranked one.
4. **Behaviour is driven by the same latent intent** as conversion, with noise. The model learns
   from realistic, imperfect signals, not from the truth.
5. **Truth in a separate file** (`data/truth.duckdb`) that only the simulator and the measurement
   evaluation may reference, enforced by an architecture test.
6. **A trap ledger** counts every planted defect and is the test oracle for L1 and L2.

## Consequences
- L5's headline result is checkable: the estimate must cover the known SATE.
- The pipeline must run in two passes (simulate → … → activate → respond → collect → … → measure).
  The demo orchestration in Step 4 has to model that.
- A test enforces that no launch-lead record is dated after its decision moment. Without it, a
  future change could leak the outcome into phase 1 unnoticed.
- The causal parameters are tuned for realism *and* power: ≈7 % baseline conversion, ≈+2.7 p.p.
  effect, ±1.0 p.p. confidence interval with a 30 % holdout at full scale.

## Alternatives considered
- **Generate everything up front and compare against a hidden flag.** Simpler, but the stack's
  decision wouldn't cause anything, and the measurement wouldn't estimate anything.
- **Constant effect.** Easier to check, but it removes the most interesting finding: targeting by
  propensity wastes treatment on leads who would buy anyway.
- **Independent draws for Y0 and Y1.** Equally unbiased, but noisier, and individual treatment
  effects could be negative, which is not a plausible story for a nurture email.
