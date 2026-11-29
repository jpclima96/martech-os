# L3 · Models

> Article: *"Predict, classify and generate."* What matters is *"what data can it see, and where do its
> outputs go?"*

**In this project**
- A lead **propensity score** (`lead_propensity_v1`), scored at each lead's decision moment.
  - **Features**: point-in-time, from the dbt mart
    [`fct_lead_features`](../../../warehouse/dbt/models/marts/fct_lead_features.sql). They cover
    activity strictly before the decision, and a time-travel test proves there is no leakage.
  - **Validation**: temporal. Fit on the earlier history months, judged on the later ones, then
    refit on all history.
  - **Model**: logistic regression, with a gradient-boosting challenger and a business rule
    evaluated on the same split.
  - **Metrics**: ROC-AUC, PR-AUC, Brier, log-loss, calibration by decile, gains and lift.
  - **Reason codes**: three per lead, from the coefficients.
- A **model card**: [docs/model-card.md](../../../docs/model-card.md).

| Module | Role |
|---|---|
| `features.py` | load the feature mart; one-hot (vocabularies from the tracking plan), log-counts, standardisation; reason labels |
| `train.py` | temporal split, model selection, challenger and rule, metrics, refit, scoring, reason codes |
| `__init__.py` | `run()`: writes `ml.lead_scores`, `ml.model_metrics`, `ml.calibration`, `ml.gains` and `data/models/lead_propensity_v1.json` |

**Inputs → outputs:** `marts.fct_lead_features` → `ml.lead_scores` (score, decile, reasons per
lead).

**Pitfall it guards against:** scores nobody uses. Every score carries reasons a rep can read, and
L4 maps it to a decision.

**Status:** ✅ Step 3.
