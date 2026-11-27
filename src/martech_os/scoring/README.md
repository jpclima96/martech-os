# L3 · Models

> Article: *"Predict, classify and generate."* What matters is *"what data can it see, and where do its
> outputs go?"*

**In this project (Step 3)**
- A lead **propensity score** trained on the customer record, with a **temporal** train/test split
  (no leakage from the future).
- Evaluation a hiring manager would ask for: ROC-AUC, PR-AUC, calibration, cumulative gains by decile.
- A **model card**: intended use, features, limits, monitoring plan.
- Optional: an uplift model, to target persuadable leads instead of likely buyers (see L5).

**Inputs → outputs:** `dim_contacts` + `fct_events` → one score and reason code per lead.

**Pitfall it guards against:** scores nobody uses — every output is mapped to a decision in L4.

**Status:** planned — Step 3.
