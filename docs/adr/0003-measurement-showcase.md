# ADR 0003 — Measurement is the showcase; collection and modelling carry equal rigour

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
The project targets analytics engineering and marketing measurement roles. Implementing all five
layers with equal depth would dilute the message and take too long. The article itself warns:
*"Pick one use case and trace it end to end. Don't boil the ocean."*

## Decision
- **One use case** (lead → qualification → nurture) traced through all five layers.
- **L5 Measurement is the showcase:** pre-registration, power analysis, naive vs. incremental,
  CUPED variance reduction, heterogeneous effects by score decile, and recovery of the planted truth.
- **L1 and L2 get equal rigour** — tracking plan, data contracts, quarantine, dbt layering,
  identity resolution, model contracts and tests — because that is the analytics-engineering half of
  the target role and because the article says data readiness decides results.
- **L3 and L4 are correct but deliberately lean:** a well-validated propensity model with a model
  card, and a governed reverse-ETL sync. No model zoo.

## Consequences
- The headline of the project is a measurement result, backed by visible data engineering.
- Stretch work (uplift targeting, multi-touch attribution, media mix modelling) is out of scope for
  v1 and listed in the roadmap.

## Alternatives considered
- **Equal weight on all layers** — more complete, but slower and with no clear headline.
- **Engineering-only showcase** — strong for martech engineering, weak for measurement roles.
