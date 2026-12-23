# ADR 0010 — Stratified primary estimate, Lin adjustment instead of classic CUPED, and a gate before targeting

- **Status:** Accepted
- **Date:** 2026-12-23

## Context
Step 5 runs the [pre-registered analysis](../experiment-design.md). The plan fixed *what* to
estimate. Three choices of *how* were left open, and each changes what the memo can claim:
- **the primary estimator** for a design stratified by score decile;
- **the variance reduction** the plan calls "CUPED-style";
- **the decile-level targeting rule**: the plan targets deciles only "if the heterogeneity analysis
  shows a gradient".

## Decision
1. **Primary: the stratified difference in means.**
   - Effect = Σ w_s (ȳ_T,s − ȳ_C,s), with stratum-size weights w_s = N_s / N.
   - Variance = Σ w_s² (s²_T,s / n_T,s + s²_C,s / n_C,s): the Neyman variance per stratum, a
     sum of per-stratum terms.
   - It mirrors the design (randomised within deciles), needs no model, and a reader can redo it
     in a spreadsheet.
2. **Variance reduction: Lin's regression adjustment with HC2 errors, not classic CUPED.**
   - y ~ T + x̃ + T·x̃ + stratum dummies, where x̃ are the pre-decision covariates, centred.
   - Classic CUPED uses one pre-period copy of the outcome. A new lead has no pre-period
     conversion, so the covariates are its behaviour before the decision.
   - Lin's interacted, centred form is consistent for the ATE even when the regression is wrong,
     and never less precise asymptotically. HC2 is the robust error that matches the Neyman
     variance in randomised experiments.
   - It is reported next to the stratified estimate, never instead of it.
3. **The gradient is tested before deciles are picked.**
   - Cochran's Q across the ten decile effects (α = 0.05) operationalises "shows a gradient".
   - No gradient: nurture everyone eligible.
   - Gradient: nurture the deciles with a positive effect at ≥ 80% one-sided confidence.
   - The 80% rule was written into the pre-registration before the analysis code ran. The choice
     of Q was made after a first run had shown the decile table, and the pre-registration says so.
     The gate itself was in the original plan; only the test that implements it came later.
   - Changing `activation/rules.yaml` stays a human decision.

## Consequences
- **At full scale the adjustment buys almost nothing**, and the memo says so: the stratified CI is
  1.9% narrower than a plain difference in means, and Lin/HC2 is about the same. The score is the
  stratifier and already summarises the covariates. An honest null result on variance reduction is
  worth more than a tuned covariate list.
- **The gate stops the winner's curse.** Without it, picking deciles by their estimated effect
  selected 7 deciles worth 287 incremental conversions as measured, but 244 against the truth.
  Nurturing everyone is worth 349 by the truth. Q's p = 0.27 says the decile differences are noise,
  and the true uplift is indeed flat (2.1–3.2 p.p.).
- **Retraining data is flagged, not cleaned.** The launch cohort's outcomes include the nurture's
  effect, so `measurement.retraining_set` marks which leads may stand for "untreated" (holdout and
  non-eligible).

## Alternatives considered
- **Lin adjustment as the primary.** Usually more precise, but a model-based primary invites the
  question "which covariates, and when were they chosen?". The design-based estimate answers
  nothing beyond the design.
- **Classic CUPED on the score alone.** Close to the stratification it would duplicate, since the
  strata are score deciles.
- **Target by the best estimated deciles directly.** It overstates its own gain (see above). An
  uplift model is the proper tool, and it is out of scope for v1 ([roadmap](../roadmap.md)).
- **A Bonferroni test per decile.** It controls false positives but answers the wrong question.
  "Do the effects differ?" is a single question, and Q tests it.
