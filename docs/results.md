# Results — did the AI nurture cause more sales?

> The decision memo of the launch experiment, run exactly as
> [pre-registered](experiment-design.md). These are the full-scale numbers (seed 42,
> `make demo`). Each run writes its own memo to `data/reports/experiment_report.md`.
> Sections marked *simulation only* use the simulator's truth, which no real team has. They grade
> the analysis, which never reads the truth itself.

## The answer
**Yes. The AI nurture raised 60-day conversion by +2.39 p.p. (95% CI +1.38 to +3.39 p.p.,
p ≈ 3·10⁻⁶): roughly 300 extra customers on this quarter's 12,532 eligible leads, about one in
40 nurtured leads.** The effect shows up in every part of the score, not just at the top.
Recommendation: keep the nurture for **every eligible lead**, not only the top-score leads.

The *simulation only* check: the true effect on these leads was **+2.81 p.p.** The interval
covers it, and the estimate is 0.8 standard errors low.

![Naive vs incremental](img/effect_naive_vs_incremental.png)

## 1. Checks, before any outcome was read

| Check | Result | Verdict |
|---|---|---|
| Sample ratio (χ², α = 0.001) | 3,760 / 12,532 = 30.0% holdout vs 30% planned · p = 0.99 | Randomisation intact |
| Balance (6 pre-decision covariates) | Largest standardised difference 0.028 (threshold 0.1) | Arms comparable |

With an SRM the run would have stopped and reported no effect. A test forces one to show that
it does.

## 2. Primary estimate

| Estimate | Effect (p.p.) | 95% CI | Note |
|---|---|---|---|
| **Stratified by score decile (primary)** | **+2.39** | **+1.38 to +3.39** | Neyman variance, stratum-size weights |
| Plain difference in means | +2.38 | +1.36 to +3.40 | The stratified interval is 1.9% narrower |
| Adjusted for pre-decision behaviour (Lin, HC2) | +2.37 | +1.36 to +3.37 | 0.2% wider than the stratified |
| Incremental MRR per eligible lead (secondary) | R$ +7.29 | R$ +2.86 to +11.73 | ≈ R$ 91k MRR on the quarter's eligible leads |

**On "CUPED".** Regression adjustment on six pre-decision covariates adds nothing beyond the
stratification. The strata are score deciles, and the score was built from those same behaviours.
The memo reports this rather than hunting for a covariate set that narrows the interval.
[ADR 0010](adr/0010-stratified-primary-lin-adjustment-heterogeneity-gate.md) explains why Lin's
adjustment replaces classic CUPED here.

## 3. What a team without a holdout would have reported

| Claim | Number | What's wrong with it |
|---|---|---|
| "Our top-score nurtured leads converted at 16.3%, vs 6.7% for everyone else" | **+9.57 p.p.** | Measures who was picked: the same deciles convert at about 13% with no nurture at all |
| "Nurtured leads converted at 9.4%, vs 6.7% for everyone else" | +2.73 p.p. | The comparison group includes the non-eligible, who differ on consent and engagement. It lands near the truth by coincidence |
| "Up from 7.1% last quarter" | +2.34 p.p. | Different season, different leads |

A propensity-targeting team would report the first line: four times the real effect. Only the
holdout separates the nurture's effect from the score's selection.

## 4. Who the nurture helps

![Effect by decile](img/effect_by_decile.png)

| Decile | Nurtured | Holdout | Effect (p.p.) | 95% CI | True uplift *(simulation only)* |
|---|---|---|---|---|---|
| 1 (most likely to buy) | 22.3% | 19.5% | +2.82 | −1.96 to +7.60 | 2.5 |
| 2 | 15.0% | 11.4% | +3.62 | −0.32 to +7.56 | 3.1 |
| 3 | 11.3% | 7.6% | +3.66 | +0.27 to +7.04 | 3.2 |
| 4 | 10.4% | 8.0% | +2.31 | −1.11 to +5.74 | 3.2 |
| 5 | 7.5% | 6.9% | +0.54 | −2.51 to +3.59 | 3.1 |
| 6 | 5.8% | 6.1% | −0.31 | −3.18 to +2.56 | 2.9 |
| 7 | 6.2% | 2.4% | +3.80 | +1.56 to +6.04 | 2.8 |
| 8 | 6.6% | 3.0% | +3.64 | +1.23 to +6.05 | 2.6 |
| 9 | 3.7% | 3.0% | +0.75 | −1.42 to +2.91 | 2.3 |
| 10 | 4.2% | 1.1% | +3.08 | +1.33 to +4.82 | 2.1 |

**Is there a gradient?** Cochran's Q = 11.1 on 9 df, **p = 0.27: no.** The pre-registration
targets deciles only "if the heterogeneity analysis shows a gradient". The test itself (Q at
α = 0.05) was fixed after a first look at this table, and the
[pre-registration](experiment-design.md) discloses that. The dips in deciles 5, 6
and 9 are sampling noise: each decile has about 1,250 leads, and the CIs are ±3–5 p.p. wide. The
truth agrees: the true uplift is nearly flat (2.1–3.2 p.p.), and all ten CIs cover it.

## 5. Recommendation — targeting next quarter

![Targeting policies](img/targeting_policies.png)

| Policy | Deciles | Leads nurtured | Incremental conversions (measured) | Per 1,000 nurtured | *True* incremental conversions *(simulation only)* |
|---|---|---|---|---|---|
| **Nurture everyone eligible (recommended)** | 1–10 | 12,532 | 299 | 23.9 | **349** |
| Nurture the top of the score | 1–3 | 3,851 | 129 | 33.6 | 113 |
| Nurture deciles with a positive effect at 80% confidence | 1–4, 7, 8, 10 | 8,754 | 287 | 32.8 | 244 |

- **Everyone, because the marginal lead still pays.** A nurture email costs almost nothing, so
  what matters is the total of extra customers, not the rate per email. Restricting to the top
  three deciles gives up more than half of them. The higher "per 1,000" of the narrower policies
  comes from fewer leads, not better targeting: the true uplift is flat.
- **The tempting selection is a trap.** Picking deciles by their measured effect promises 287
  conversions but delivers 244 against the truth (winner's curse). That is why the pre-registered
  gate comes first.
- **The decision stays human.** `measurement.targeting_policy` (version `targeting_v1`) records the
  recommendation. `activation/rules.yaml` changes only after sign-off.
- **Retraining.** The launch cohort's outcomes include the nurture's effect. The next score is
  trained only on leads that `measurement.retraining_set` flags `usable_as_untreated` (holdout and
  non-eligible), or it models the treatment explicitly.

## 6. Limits
- **One quarter, one seed.** The CI says what this sample supports. At small scale (≈ 1,500
  randomised leads) the same analysis gives +1.29 p.p. [−1.71, +4.29]: it still covers the truth,
  but cannot rule out zero. The pre-registered minimum detectable effect (1.4 p.p.) assumed full
  scale.
- **Intention to treat.** The arm is the assignment. Two treatment leads never reached the ESP
  list (8,770 of 8,772), so the effect of receiving the nurture is marginally larger.
- **Average, not individual.** Deciles of a propensity score are a coarse lens on who is
  persuadable. An uplift model is the proper tool, and it is out of scope for v1.
- **Short horizon.** The outcome is conversion within 60 days. Whether the nurture creates
  customers or brings purchases forward needs a longer window.

## 7. Truth recovery *(simulation only)*
`mos scorecard` grades the analysis against the potential outcomes of every randomised lead:

| Check | Result |
|---|---|
| ✓ 95% CI covers the true effect | +2.39 [+1.38, +3.39] vs SATE +2.81 · error −0.42 p.p. (−0.8 SE) |
| · Variance reduction | SE 1.9% smaller than a plain difference (stratified) · 1.7% (Lin/HC2) |
| · Effect by decile vs true uplift | 10/10 decile CIs cover the true uplift · Spearman ρ = +0.37 (little gradient to find) |
| ✓ Recommended policy vs top of score | Everyone 349 true conversions vs 113 for the top three deciles |

CI runs the same grading on a small-scale world, and any failed check fails the build.
