# ADR 0002 — Synthetic data with planted causal truth

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
A measurement project has to show that its method finds the *true* effect. With real data the true
effect is unknown, so any estimate is unfalsifiable. Public datasets (e.g. Kaggle lead-scoring sets,
the GA4 sample in BigQuery) have no known causal effect, and reviewers have seen them many times.

## Decision
Generate the data with a seeded **simulator** that models a fictional SMB lead-generation business:
- each lead has a latent intent that drives behaviour and baseline conversion;
- AI-driven nurture has a **planted, heterogeneous treatment effect** (near zero for leads who would
  buy anyway, larger for mid-intent leads);
- **data-quality traps are planted on purpose**: duplicate identities, missing consent, inconsistent
  UTMs, late-arriving events, bot traffic.

Ground truth is written to a separate, clearly named area. Only the L5 evaluation step may read it;
a test enforces that no other layer does.

## Consequences
- L5 can report *"planted effect X, estimated Y [95% CI]"* — a falsifiable, checkable claim.
- The naive-vs-incremental trap from the article can be demonstrated with real numbers.
- Every L1/L2 safeguard has a real problem to catch, so tests are meaningful, not decorative.
- Results describe a simulation; the README and case study must say so plainly.

## Alternatives considered
- **Public dataset** — realistic but no ground truth; overused.
- **Hybrid** (GA4 sample events + synthetic CRM) — realistic events, but stitching two worlds adds
  complexity without improving the measurement story.
