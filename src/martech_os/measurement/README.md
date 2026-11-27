# L5 · Measurement — the showcase layer

> Article: *"A model that targets the people most likely to convert will look brilliant in a naive
> report, because they'd have converted anyway. Only a holdout group tells you the incremental effect."*

**In this project (Step 5)**
- A **pre-registration** written before "launch": hypothesis, primary metric, randomisation unit,
  holdout share, minimum detectable effect and a **power analysis**.
- The **naive report vs. the incremental estimate**, side by side.
- Variance reduction with **CUPED**, and **heterogeneous effects** by score decile (CATE).
- **Truth recovery**: the estimate is checked against the effect planted by the simulator — the
  only place in the pipeline allowed to read ground truth.
- The **feedback loop**: outcomes written back as training data for the next model version.

**Inputs → outputs:** activation log + conversions → effect estimates, confidence intervals,
decision memo, retraining data.

**Pitfall it guards against:** measuring without a holdout.

**Status:** planned — Step 5.
