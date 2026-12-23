# Roadmap

Built in public, one layer per pull request. Each step is planned, reviewed and merged on its own.

| Step | Layer | Deliverables | Status |
|---|---|---|---|
| 0 | Foundation | Architecture, ADRs, repo scaffold, `mos` CLI, dbt project, CI | ✅ Done |
| 1 | L0 + L1 · Simulator and data collection | Synthetic SMB business with planted truth and data-quality traps; tracking plan; data contracts; validation + quarantine; raw load | ✅ Done |
| 2 | L2 · Customer record | dbt staging → identity resolution → marts; model contracts; tests; system-of-record matrix; dbt docs; scorecard vs the planted truth | ✅ Done |
| 3 | L3 · Models | Lead propensity score on point-in-time dbt features, temporal validation, calibration, gains, challenger, reason codes; model card | ✅ Done |
| 4 | L4 · Activation | Stratified deterministic randomisation (30 % holdout); reverse ETL to a simulated CRM/ESP; dedicated fields; logged, idempotent, reversible batches; consent gate; the world's response phase, reacting to the destination; experiment design (pre-registration) | ✅ Done |
| 5 | L5 · Measurement | Run the [pre-registered analysis](experiment-design.md): SRM and balance; naive vs. incremental; CUPED; CATE by decile; truth recovery; feedback loop | ⏳ Next |
| 6 | Dashboard | Streamlit app (one page per layer), deployed live; dbt docs on GitHub Pages | ⏳ Planned |
| 7 | Case study | Final README, case study (EN + PT-BR), diagrams, demo GIF | ⏳ Planned |

## Out of scope for v1 (stretch)
- Uplift modelling to target persuadable leads instead of likely buyers.
- Multi-touch attribution (position-based, Markov) on the same touchpoints.
- Media mix modelling on channel spend.
- Generative nurture copy (LLM) with brand-voice guardrails.
