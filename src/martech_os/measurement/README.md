# L5 · Measurement — the showcase layer

> Article: *"A model that targets the people most likely to convert will look brilliant in a naive
> report, because they'd have converted anyway. Only a holdout group tells you the incremental effect."*

**In this project (Step 5)**
- **Pre-registered.** [docs/experiment-design.md](../../../docs/experiment-design.md) fixed the
  hypothesis, primary metric, unit, holdout share, power and analysis order before any outcome was
  read. `analysis.py` runs that plan, in that order.
- **Checks first.** A sample-ratio mismatch (χ², α = 0.001) stops the run: no effect is reported,
  not even a stale one. Covariate balance is reported as standardised differences.
- **The incremental effect.**
  - Primary: the stratified difference in conversion, with Neyman variance.
  - Variance reduction: Lin's regression adjustment with HC2 errors ("CUPED-style"), reported next
    to the primary estimate, never instead of it.
  - Secondary: incremental MRR.
  - [ADR 0010](../../../docs/adr/0010-stratified-primary-lin-adjustment-heterogeneity-gate.md)
    explains the choices.
- **Who it helps.** The effect by score decile, with a pre-declared gate (Cochran's Q) before any
  decile is singled out.
- **The naive report next to it.** Shown on the same chart: what a team without a holdout would
  have claimed.
- **The feedback loop** (`feedback.py`):
  - a versioned targeting policy (`measurement.targeting_policy`) that compares nurturing everyone,
    the top of the score, and an effect-based selection;
  - the retraining set (`measurement.retraining_set`), which flags which outcomes may stand for
    "untreated".
  - Changing `activation/rules.yaml` stays a human decision.
- **The memo** (`report.py`): `data/reports/experiment_report.md` plus three charts. The committed
  full-scale version is [docs/results.md](../../../docs/results.md).
- **Truth recovery** (`scorecard.py`, evaluation only):
  - does the 95% CI cover the true effect, and do the decile CIs cover the true uplift?
  - what does each targeting policy really buy?

  `analysis.py` and `feedback.py` never read the truth, and an architecture test enforces it.

**Inputs → outputs:** `marts.fct_experiment` → `measurement.*` tables (checks, balance, estimates,
effects by decile, naive, targeting policy, retraining set), the decision memo and its charts.

**Run it:** `mos measure` after `mos demo`. `mos scorecard` grades it against the truth.

**Pitfall it guards against:** measuring without a holdout.

**Status:** ✅ Step 5.
