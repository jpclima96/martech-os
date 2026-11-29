# Roadmap

Built in public, one layer per pull request. Each step is planned, reviewed and merged on its own.

| Step | Layer | Deliverables | Status |
|---|---|---|---|
| 0 | Foundation | Architecture, ADRs, repo scaffold, `mos` CLI, dbt project, CI | ✅ Done |
| 1 | L0 + L1 · Simulator and data collection | Synthetic SMB business with planted truth and data-quality traps; tracking plan; data contracts; validation + quarantine; raw load | ✅ Done |
| 2 | L2 · Customer record | dbt staging → identity resolution → marts; model contracts; tests; system-of-record matrix; dbt docs; scorecard vs the planted truth | ✅ Done |
| 3 | L3 · Models | Lead propensity score on point-in-time dbt features, temporal validation, calibration, gains, challenger, reason codes; model card | ✅ Done |
| 4 | L4 · Activation | Reverse ETL to simulated CRM/email; dedicated fields; logged, idempotent, reversible batches; consent gate; holdout; the world's response phase (`simulator.respond`) | ⏳ Next |
| 5 | L5 · Measurement | Pre-registration (30 % holdout, per the Step 1 power check); power analysis; naive vs. incremental; CUPED; CATE by decile; truth recovery; feedback loop | ⏳ Planned |
| 6 | Dashboard | Streamlit app (one page per layer), deployed live; dbt docs on GitHub Pages | ⏳ Planned |
| 7 | Case study | Final README, case study (EN + PT-BR), diagrams, demo GIF | ⏳ Planned |

## Out of scope for v1 (stretch)
- Uplift modelling to target persuadable leads instead of likely buyers.
- Multi-touch attribution (position-based, Markov) on the same touchpoints.
- Media mix modelling on channel spend.
- Generative nurture copy (LLM) with brand-voice guardrails.
