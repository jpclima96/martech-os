# ADR 0007 — Incremental GA4 staging with a lookback window; the demo rebuilds in full

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
GA4's BigQuery export writes one table per day, and rows for a day can keep arriving for up to 72
hours. The simulator plants this: 2% of GA4 rows land in a later daily export than their
`event_date`.

The common incremental pattern ("process event dates after the latest one loaded") has a gap. A row
for a date already processed, arriving late, is skipped for good. The error is silent and small,
and it never heals.

At the same time, L1 reloads `raw` in full on every `mos collect` (ADR 0005), and a re-simulated
world with another seed is a different world.

## Decision
1. **`stg_ga4__events` is incremental with a lookback window.**
   - Materialisation: `delete+insert` on `event_date`.
   - Each run reprocesses the last `ga4_lookback_days` (default 3) days before the latest
     `event_date` already loaded. Late rows fall inside the window and are picked up.
2. **A test proves it on the planted data.**
   - It loads up to a cut-off export, then the rest incrementally.
   - With the window, the table equals a full refresh.
   - With `ga4_lookback_days = 0`, exactly the rows that arrived late across the cut-off are
     missing.
3. **`mos transform` (and so `make demo`) builds with `--full-refresh`.** An incremental build on
   top of a re-simulated world would mix two worlds. `make dbt` runs a plain `dbt build`, which
   exercises the incremental path.

## Consequences
- The production pattern is real and tested, not just configured.
- The scorecard checks that every planted late row is in staging.
- The window is a cost/correctness dial. Each run reprocesses `lookback + 1` days instead of one,
  which is cheap next to losing data.

## Alternatives considered
- **Increment on the export date (`_export_date`).** It catches late rows too. But on real GA4 the
  same daily table is rewritten in place, so there is no reliable "arrived at" column to increment
  on. Event-date partitions with a lookback are the portable pattern.
- **Full refresh only.** It is correct and simple here, but it hides the problem the project is
  meant to show.
