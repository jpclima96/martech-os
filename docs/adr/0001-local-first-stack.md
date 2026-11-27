# ADR 0001 — Local-first stack, cloud optional

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
This is a portfolio project. Its readers — recruiters and hiring managers in analytics engineering
and marketing measurement — will spend seconds deciding whether to look further, and the technical
ones will want to run it. Anything that requires creating accounts, granting credentials or paying
for a cloud warehouse stops most of them.

At the same time the job market expects familiarity with warehouse + dbt workflows (BigQuery,
Snowflake), not just notebooks.

## Decision
Run everything locally on **DuckDB**, transformed with **dbt (dbt-duckdb)**, orchestrated by a small
Python CLI (`mos`) and a Makefile. `make setup && make demo` reproduces the full stack with no
credentials and zero cost. A **BigQuery target** is sketched in `warehouse/dbt/profiles.yml` so the
same dbt models can be run in the cloud.

## Consequences
- Anyone can reproduce the results; CI runs the whole pipeline on every pull request.
- dbt models must stay portable SQL (avoid DuckDB-only functions where a standard one exists).
- No real "live" CRM or email tool: activation targets are simulated (see L4). This is honest about
  being a demo and keeps the project runnable offline.

## Alternatives considered
- **BigQuery + Looker Studio + HubSpot free tier** — closest to real job stacks, but needs accounts,
  credentials and network access; nobody else can rerun it.
- **Notebooks only** — fastest to write, but shows no engineering discipline (tests, contracts, CI).
