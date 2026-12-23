# L0 · The simulated world

The simulator builds the business the stack serves: **CaixaFlow**, a fictional B2B SaaS that sells
financial-management software to Brazilian SMBs. It generates a year of marketing data, emitted the
way the business's own tools would emit it, and it plants two things the rest of the project must
find on its own:

1. **A known causal effect.** AI-driven nurture raises the chance that a lead buys, by an amount
   that differs from lead to lead and is stored per lead.
2. **Known data-quality defects.** Every malformed record, dirty UTM, duplicate delivery and split
   identity is counted in a *trap ledger*. Each downstream layer is tested against that ledger.

Code: [`src/martech_os/simulator`](../src/martech_os/simulator) · CLI: `mos simulate [--scale] [--seed]`
· decision record: [ADR 0004](adr/0004-closed-loop-simulation.md).

## The funnel

```
visitor ──► lead (form: ebook · newsletter · demo_request · free_trial)
        ──► demo / trial ──► paid subscription  (target: subscription_started ≤ 60 days after the lead)
```

Six acquisition channels: Meta, Google Ads and LinkedIn (paid, with campaigns and daily spend),
organic search, referral and direct. Anonymous visitors who never convert (0.8 per lead) and bot
sessions (0.06 per lead) share the same website.

## The causal model

Each lead is a person with a latent **purchase intent** `z`. Intent depends on the channel (search
brings more intent than social) and is never observed. Everything the stack *can* see is noisy
evidence of it: pages viewed, visits to `/pricing`, form type, email engagement.

```
z   ~ Normal(channel shift, 1)
p0  = sigmoid(−3.6 + 1.5·z + company-size effect + role effect)     baseline: P(buy | standard path)
τ   = 0.05 · exp(−(z − 0.3)² / (2 · 0.7²))                          uplift of AI nurture
p1  = min(p0 + τ, 0.99)                                             P(buy | AI nurture)
```

The uplift is **bell-shaped in intent**. It peaks for the persuadable middle and is close to zero
for leads who would buy anyway. A propensity score (L3) ranks leads by `p0`, so *"high score"* and
*"high uplift"* are different people on purpose. L5 must show this, not assume it.

**Potential outcomes with common random numbers.** One uniform draw `U` per lead decides both
worlds:

```
Y0 = U < p0        outcome on the standard path
Y1 = U < p1        outcome with AI nurture        (Y1 ≥ Y0: treatment never hurts a lead)
```

Both outcomes are stored for every launch lead, so the **true effect in the sample** (SATE) is known
exactly, and so is its expected value (ATE). A conversion happens on a day drawn from
`decision_day + 1 + Gamma(2, 9)`, capped at the 60-day window. The subscription starts in the half
day before that day's mark, so "converted within 60 days" is never ambiguous. No lead converts before the stack has
had a chance to act.

## The timeline: a closed loop

| Period | Months | What the simulator emits |
|---|---|---|
| History | 1–9 (Jan–Sep 2025) | Everything: business as usual (newsletter only, no AI nurture), outcomes observed. **Training data for L3.** |
| Launch cohort | 10–12 (Oct–Dec 2025) | **Phase 1** (`mos simulate`): only what each lead does in its first 7 days, up to the *decision moment*. |
| | | **Phase 2** (`mos respond`, run by `mos demo` after L4): what happened next, and the outcome of the arm each lead actually got. |

```mermaid
sequenceDiagram
    participant W as L0 world
    participant S as Stack (L1→L4)
    participant D as CRM · ESP (destinations)
    participant M as L5 measurement
    W->>S: phase 1 — history + launch leads up to day 7
    S->>S: L3 scores · L4 randomises treatment / holdout
    S->>D: reverse ETL — ai_* fields · ai_nurture list
    D->>W: who is on the nurture list
    W->>S: phase 2 — deferred activity · nurture emails · outcomes (Y1 if nurtured, else Y0)
    S->>M: treated vs. holdout conversion (Step 5)
    W-->>M: ground truth (evaluation only)
```

**The world is generated once.** Phase 1 generates every lead's whole 60-day behaviour. What a
launch lead does after its decision moment (sessions, newsletter, demos, trials) is **deferred**:
it is rendered next to the truth (`data/truth_deferred/`) and not published. The launch cohort is
never drawn differently from history, only cut. Otherwise pre-decision behaviour would differ
between the cohorts the model is trained on and the one it scores (train/serve skew), and a test
checks that the two cohorts look alike before the decision.

This is the property that makes the measurement honest. The stack decides **before** the outcome
exists, as it would in production. A test enforces it: no CRM or GA4 record of a launch lead in the
phase-1 delivery is dated after that lead's decision moment.

**Phase 2 — the world responds** ([`respond.py`](../src/martech_os/simulator/respond.py)). It reads
the **ESP's `ai_nurture` list in the destinations**, not the stack's intended assignments, so a
failed sync, a consent block or a rollback is what the world sees
([ADR 0009](adr/0009-world-reacts-to-the-destination.md)). It then publishes a later delivery next
to phase 1's files, which it never touches:
1. the deferred activity, unchanged (`*/response_*`, `ga4/events_*_response`);
2. the 5-email AI nurture sequence, for leads on the list only (`email/outcome_*`);
3. the subscriptions: **Y1** for leads on the list, **Y0** for every other launch lead
   (`billing/outcome_*`). These subscriptions were pre-drawn in phase 1 for every potential buyer,
   so nothing is redrawn after the decision.

It writes `_response_manifest.json`, which L1 loads, and from then on L2 shows the launch outcomes.
It also records what it realised (`realised_assignment`) in the truth. Running it twice gives the
same files.

## Calibration at `full` scale (seed 42)

| | |
|---|---|
| Leads | 60,000 (5,000 / month) — 15,000 in the launch cohort |
| Eligible launch leads (marketing consent = yes) | 12,740 |
| Baseline conversion, history | 7.04 % |
| True effect, expected (ATE) | +2.75 p.p. |
| True effect, this sample (SATE) | +2.66 p.p. |
| Records written | Phase 1: 1.53 M in 481 files (87 MB gzipped) · phase 2: 214 k in 163 files |
| Randomised by L4 (consented, no unsubscribe before the decision, first form not quarantined) | 12,532: 8,772 nurture / 3,760 holdout |
| True effect on exactly those leads (the L5 target) | **+2.81 p.p.** (expected +2.78 p.p.) |

**Power check for the Step 5 pre-registration.** With 12,740 eligible leads, the 95 % confidence
interval of the effect is about **±1.15 p.p. with a 20 % holdout** and **±1.02 p.p. with a 30 %
holdout**. A +2.7 p.p. effect is detectable either way. The 30 % holdout buys a tighter interval
and is the default to pre-register.

Heterogeneity by baseline decile follows the planted bell: the top decile (`p0` ≈ 33 %) has an
uplift of 0.8 p.p., while deciles 6–7 have about 4.7 p.p.

**Scales.** `full` (5,000 leads/month, the `make demo` default), `small` (600, CI) and `tiny` (60,
tests). Scales change only volume. Every behaviour and trap *rate* is identical, so the test suite
exercises the same code paths as the demo. Every number lives in
[`params.py`](../src/martech_os/simulator/params.py), next to its rationale.

## What lands where

The simulator **never writes to the warehouse.** It writes exports into `data/landing/`, which is
what a team would receive from each tool:

| Source | Files | Shape |
|---|---|---|
| `ga4` | `ga4/events_YYYYMMDD.jsonl.gz` | One file per daily export, in the GA4 → BigQuery export schema (nested `event_params`, `privacy_info`, `collected_traffic_source`, …). No PII. |
| `crm` | `crm/received_YYYY-MM.jsonl.gz` | Contract events: `lead_created`, `demo_booked`, `trial_started`. |
| `email` | `email/received_YYYY-MM.jsonl.gz` | `email_sent / opened / clicked / unsubscribed`. Only for leads with marketing consent. |
| `billing` | `billing/received_YYYY-MM.jsonl.gz` | `subscription_started` (billing email, plan, MRR). |
| `ads` | `ads/{platform}_YYYY-MM.csv` | Daily spend, impressions and clicks per campaign. |
| | `_manifest.json` | Seed, config, and row count + sha256 for every file. |

The **ground truth** goes to a separate file, `data/truth.duckdb`:

| Table | Content |
|---|---|
| `lead_outcomes` | Per person: cohort, channel, intent, `p0`, `τ`, `p1`, `U`, `Y0`, `Y1`, conversion day, decision moment |
| `identity_map` | Person → every record that belongs to them (CRM lead ids, GA4 client ids, billing accounts), with a `detail` (primary / repeat lead, primary / second device) — the answer key for identity resolution |
| `persons` | Who is behind every person id: `lead`, `anonymous` visitor or `bot` — the answer key for the bot filter |
| `launch_subscriptions` | The subscription each launch lead *would* start if it converts (drawn in phase 1) |
| `realised_assignment` | Written by phase 2: who was on the nurture list and the outcome they realised |
| `trap_ledger` | Exact planted count per (source, trap, detail) |
| `summary`, `world_config` | Headline numbers and the config that produced them |

Only `martech_os.simulator` and `martech_os.measurement` may reference the truth file. An
architecture test fails CI if any other module mentions it.

## Trap catalogue

| Trap | Source | Planted as | Caught by |
|---|---|---|---|
| Missing required field | GA4, CRM, email | `event_timestamp` / `lead_id` / `event_id` dropped | **L1** quarantine |
| Wrong type | GA4, CRM, billing, ads | timestamp as string; `consent_marketing: "yes"`; `mrr_brl: "R$ 149,00"`; `clicks: "n/a"` | **L1** quarantine |
| Unknown event | GA4, email | tag typo `page_veiw`; `email_bounced` not in the plan | **L1** quarantine |
| Missing required GA4 param | GA4 | `generate_lead` without `form_id` | **L1** quarantine |
| Invalid format / value | CRM | email without a domain; `company_size` outside the enum | **L1** quarantine |
| Out of range | ads | negative spend | **L1** quarantine |
| Malformed JSON | GA4, email | truncated line | **L1** quarantine |
| Dirty UTMs | GA4, CRM | known variants (`Facebook`, `fb`, `paid-search`) · unknown typos (`facebok`) · stripped on paid clicks | **L1** reports, **L2** normalises |
| Consent | GA4, CRM | analytics consent refused (no client id) · marketing consent refused / not recorded | L1 captures, **L4** gates |
| Duplicate delivery | CRM, email | same `event_id` delivered twice | **L2** dedup |
| Late arrival | GA4, email | row lands 1–3 days after it happened | **L2** incremental window |
| Split identity | CRM, GA4, billing | second form fill (email with different case/spacing or a `+tag`) · second device · billing email = finance mailbox or personal address | **L2** identity resolution |
| Bot traffic | GA4 | fast, deep, data-centre sessions | **L2** filter |

Each malformed record carries **exactly one** defect, and each class is planted at least twice even
at `tiny` scale. That makes the ledger usable as a test oracle: L1's quarantine must equal it record
for record.

## Determinism

Everything derives from one seed through independent `numpy` streams
(`SeedSequence.spawn`), one per concern (world, identity, web, tags, CRM, …). Changing how one
source is generated doesn't shift the random draws of another. The gzip headers carry no
timestamp, so the same seed gives **byte-identical** files, and the manifest's sha256 values prove it.

## Privacy of synthetic data

Every company domain uses the reserved `.example` TLD (RFC 2606), and every phone number uses the
unassigned `+55 00` prefix. None of the generated contacts can reach a real person.
