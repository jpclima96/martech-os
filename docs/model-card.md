# Model card — `lead_propensity_v1`

> Article: *"What data can it see, and where do its outputs go?"* This card answers both.

| | |
|---|---|
| **Predicts** | P(a new lead starts a paid subscription within 60 days), on the standard path (no AI nurture) |
| **Scored when** | At each lead's **decision moment**: 7 days after the lead (`fct_leads.decision_at`) |
| **Algorithm** | L2-regularised logistic regression on standardised features (C = 1.0, chosen on validation log-loss) |
| **Consumers** | L4 activation (routing and nurture eligibility), sales (reason codes), L5 (stratification) |
| **Code** | [`src/martech_os/scoring`](../src/martech_os/scoring) · features: [`fct_lead_features`](../warehouse/dbt/models/marts/fct_lead_features.sql) |
| **Outputs** | `ml.lead_scores` (score, decile, 3 reason codes), `ml.model_metrics`, `ml.calibration`, `ml.gains`; artefact `data/models/lead_propensity_v1.json` |
| **Decision record** | [ADR 0008](adr/0008-calibrated-logistic-point-in-time-features.md) |

## Data it can see

- **Only data from before the decision moment.** Features come from a dbt mart that cuts every
  activity at `event_at < decision_at`. A *time-travel* test proves it: delete every raw record
  after a date, rebuild, and the features of every lead decided before that date are identical.
- **Profile**: form type, company size, role, acquisition channel group (vocabularies from the
  tracking plan's enums).
- **Behaviour before the decision**:
  - web: sessions, page views, engagement, pricing views, active days, days of research before
    the form;
  - email: opens, clicks, a click through to pricing;
  - CRM: demo booked, trial started, repeat form fills.
- **Training set**: the history cohort (Jan–Sep 2025, 44,773 leads, 7.1% converted). The launch
  cohort (Oct–Dec) is scored at its decision moment; its outcomes only arrive later, with the
  response delivery, and include the nurture's effect, so they are never used for training as
  they are (see Monitoring).

## Validation (temporal)

The model is fit on Jan–Jun leads and judged on Jul–Sep leads, which it has never seen and which
come from a later period. Then it is refit on the full history to score the launch cohort.

Full scale, seed 42; validation is 14,912 leads with 1,026 conversions:

| Model | ROC-AUC | PR-AUC | Brier | Log-loss | Top-decile lift |
|---|---|---|---|---|---|
| **Logistic (production)** | **0.736** | **0.180** | **0.0604** | **0.227** | **3.1×** |
| Gradient boosting (challenger) | 0.729 | 0.164 | 0.0610 | 0.230 | 2.9× |
| Rule: trial/demo form, or trial/demo in 7 days | 0.660 | 0.109 | 0.294 | 4.06 | 2.1× |
| Predict the base rate | 0.500 | 0.069 | 0.0641 | — | 1.0× |

The challenger does not win. The data has a handful of strong, mostly monotone signals, and the
boosted trees add variance without adding signal. The logistic model is also the one whose scores
can be explained to a sales rep.

**Calibration** (validation, by score decile). A score of 0.13 means about a 13% chance, which is
what L4's thresholds and L5's stratification rely on:

| Decile | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mean score | 21.7% | 12.6% | 9.1% | 7.0% | 5.6% | 4.6% | 3.9% | 3.3% | 2.7% | 2.0% |
| Observed | 21.3% | 13.4% | 9.2% | 6.2% | 5.0% | 3.6% | 3.3% | 2.7% | 2.2% | 1.8% |

**Gains.** The top 10% of leads hold 31% of conversions, the top 30% hold 64%, and the top 50%
hold 80%.

**Out of time, on the launch cohort**, graded against the planted truth by `mos scorecard`:
- AUC 0.716 against the leads' true outcome without nurture (validation: 0.736). It drifts from
  0.729 in October to 0.702 in December, but so does the ceiling (0.847 → 0.833). That is
  sampling noise of about ±0.016 per month, not train/serve skew: pre-decision features and the
  mean score match between cohorts, and a test checks that;
- the ceiling, the AUC of the true `p0`, is 0.839;
- Spearman(score, true `p0`) is 0.59.

The gap to the ceiling is irreducible from these signals: intent is latent and only noisily
expressed in behaviour.

## Reason codes

Each score carries up to three reasons: the features where the lead sits **above the average lead**
with a **positive** coefficient, ranked by contribution, for example "signed up for the trial
form", "viewed pricing 5×" or "came from paid search".
- A below-average value is never a reason.
- `acquisition channel = Unassigned` is excluded. It means no analytics consent, so the lead has no
  web history; the model uses it as a missing-data indicator, not as a sign of interest.

## Limits — read before using

1. **Propensity is not uplift.** The score ranks who would buy *without* help. In this world the
   AI nurture helps the persuadable middle most. The true uplift by score decile, from the top
   decile down, is 2.5 · 3.1 · 3.2 · 3.2 · 3.1 · 2.9 · 2.8 · 2.6 · 2.3 · 2.1 p.p. **Targeting the
   top decile is not the best use of nurture.** L5 measured it with a randomised holdout: the
   effect is present in every decile and no gradient is detectable, so nurturing only the top
   would give up more than half the extra customers ([results](results.md)).
2. **Consent shapes the data.** Leads without analytics consent have no web features (18% of GA4
   rows are cookieless). Their scores lean on profile and CRM signals.
3. **Collinear behaviour features.** Sessions, page views and active days move together, so
   individual coefficients (`sessions` is negative given `days_active`) should not be read as
   causal effects.
4. **One product, one market.** It is trained on a Brazilian SMB finance SaaS funnel. A new form
   type or channel is a tracking-plan change first, then a retrain.

## Monitoring plan

- **Every run:** validation AUC, Brier and calibration are written to `ml.model_metrics`. On the
  launch cohort, the score's mean and the trial and pricing rates must match history (a test
  enforces this on the simulated data).
- **When outcomes arrive** (L5 response phase): out-of-time AUC and calibration on the launch
  cohort. Retrain if AUC drops by more than 0.05, or if calibration drifts by more than 2 p.p. in
  any decile.
- **Never** retrain on treated leads without accounting for treatment: their outcomes include the
  nurture's effect. `measurement.retraining_set` flags the leads whose outcomes may stand
  for "untreated" (`usable_as_untreated`: holdout and non-eligible).
