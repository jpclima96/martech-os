# ADR 0008 — Calibrated logistic regression on point-in-time features built in dbt

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
L3 must produce a lead score that L4 can act on and that L5 can stratify by. Three choices decide
whether a reviewer trusts it:
- which model;
- where the features are computed;
- how leakage is ruled out.

The article warns: *"Models are easy to rent."* The hard part is the inputs.

## Decision
1. **Features live in dbt** (`marts.fct_lead_features`), not in Python.
   - Every behavioural feature aggregates a single activity stream cut at `event_at < decision_at`.
   - The mart has an enforced contract and sits in the same lineage as the customer record.
   - Python only reads it, trains and scores.
2. **Leakage is ruled out by a time-travel test.**
   - Delete every raw record after a cut-off, rebuild, and require identical features for every
     lead decided before it.
   - It tests the *property* ("no feature depends on the future"), not one query's filter.
3. **Validation is temporal**: fit on the earlier history months, judge on the later ones, then
   refit on all history to score the launch cohort.
4. **Production model: L2 logistic regression**, with C chosen on validation *log-loss* (which
   rewards calibration, not just ranking). A gradient-boosting challenger and a business rule are
   evaluated on the same split every run.
5. **Reason codes come from the coefficients**: features where the lead is above average and the
   effect is positive.

## Consequences
- The logistic model wins on every metric (AUC 0.735 vs 0.727 vs 0.660 for the rule) and is
  calibrated within about 1 p.p. per decile. The comparison is re-run on every build, so the choice
  stays measured.
- Feature logic is reviewable as SQL, and documented and tested like any other mart.
- Building this surfaced a **simulator bug**:
  - launch-cohort trials and demos were drawn inside a 7-day window instead of being cut from the
    same 60-day process;
  - so pre-decision behaviour differed between training and scoring (train/serve skew);
  - it is fixed, and a test now checks that pre-decision behaviour has the same distribution in
    both cohorts.

## Alternatives considered
- **Gradient boosting in production.** Here it is slightly worse and less explainable. It would
  need a separate calibration step and model-agnostic reason codes.
- **Features in pandas.** Faster to iterate, but invisible to lineage, contracts and the dbt docs,
  and leakage would be one forgotten filter away.
- **A feature store.** It is the right tool at scale, but overkill for one model. The dbt mart is
  the feature store's offline table.
