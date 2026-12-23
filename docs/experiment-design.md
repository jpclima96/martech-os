# Experiment design — AI nurture for new leads (pre-registration)

> Written **before** any outcome was analysed. Step 5 (L5) runs exactly this analysis; anything
> added later is reported separately as exploratory.

## Question
Does the AI-driven nurture sequence **cause** more new leads to start a paid subscription within
60 days, compared with the standard path (newsletter only)? And for which leads?

## Design

| | |
|---|---|
| **Unit** | A launch-cohort lead (first form submitted Oct–Dec 2025), at its decision moment: lead + 7 days |
| **Population** | Leads with marketing consent and no unsubscribe before the decision (`is_eligible_for_nurture`) |
| **Arms** | *Treatment*: the 5-email AI nurture sequence (days 7.5–28), plus the standard path · *Holdout*: the standard path only |
| **Allocation** | 70 / 30, **stratified by propensity-score decile** (exact balance per decile) |
| **Mechanism** | Deterministic: order by `sha256(salt:lead_id)` within each decile ([activation](activation.md)) |
| **Treated** | Leads that actually reached the ESP's `ai_nurture` list. Intent-to-treat = assignment, and the two coincide when the consent gate blocks nobody |

## Outcome
- **Primary:** `converted_60d`, a subscription within 60 days of the lead (`marts.fct_experiment`).
- **Secondary:** MRR of new subscriptions (BRL).

## Analysis plan (fixed now)
1. **Checks before reading any outcome.** Sample-ratio mismatch (χ², α = 0.001) and covariate
   balance on pre-decision features.
2. **Primary estimate.** Difference in conversion rate, treatment minus holdout, with a 95% CI,
   weighted by stratum (the design is stratified).
3. **Variance reduction (CUPED-style).** Regression adjustment on pre-decision covariates: score,
   trial/demo before the decision, pricing views, emails opened. Reported alongside the
   unadjusted estimate, never instead of it.
4. **Heterogeneity.** Effect by score decile (pre-specified, because the strata are deciles), with
   CIs. This answers which leads the nurture should target.
5. **Naive comparison, for contrast.** Treated converters vs all non-treated leads, including the
   non-eligible. This is what a team without a holdout would report, and it shows why the holdout
   matters.

## Power (computed in Step 1, re-checked with the realised sample)
- Eligible leads: 12,532, so 8,772 treatment and 3,760 holdout. Baseline is about 7%.
- Standard error of the difference is about 0.50 p.p., so the 95% CI half-width is about
  **±1.0 p.p.**
- The minimum detectable effect at 80% power is about **1.4 p.p.**

## Decision rule
- **Scale the nurture** if the lower bound of the 95% CI is above 0.
- **Target it** to the deciles whose effect is clearly positive, if the heterogeneity analysis
  shows a gradient.

## Not allowed
- Peeking at the outcome before this document was committed.
- Changing the primary metric, the window or the population after seeing data.
- Dropping strata.

**Evaluation (portfolio only).** The simulator knows the true effect on these exact leads (SATE
+2.81 p.p.). The L5 estimate's CI must cover it. That is the test the project sets itself.
