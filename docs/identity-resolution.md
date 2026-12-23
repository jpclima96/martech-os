# L2 · Identity resolution

> Article: *"If the same person appears as three records … every model trained on that data inherits
> the confusion."*

The simulator knows the person behind every record. Identity resolution is graded against that
answer key by `mos scorecard`, not eyeballed. Decision record:
[ADR 0006](adr/0006-deterministic-identity-graph.md).

## The problem, as planted

At full scale, 60,000 people produce:

| Source | Records | Why one person becomes several records |
|---|---|---|
| CRM | 62,954 `lead_created` | 6% fill a second form, typing their email differently (`Ana.Lima@…`, `" ana.lima@… "`, `ana.lima+caixaflow@…`). The CRM does not deduplicate. |
| GA4 | 92,529 client ids | 15% of leads also browse on a second device (new cookie, no login). 18% of rows are cookieless (no analytics consent). |
| ESP | one address per contact | The ESP stores its own normalised copy of the address. |
| Billing | 3,179 subscriptions | 2,396 bill the lead's email; **478 bill a finance mailbox** (`financeiro@<company>`); **305 bill a personal address**. |

## The graph

Records and identifiers are nodes. A record connects to the identifiers it carries:

```
crm:L0001234 ── email:ana.lima@acme.example ── crm:L0051337        (second form, +tag removed)
     │
     └── cookie:455476014.1735127028                               (hidden form field)
email:ana.lima@acme.example ── (ESP events)
```

| Identifier | Used to merge people? | Why |
|---|---|---|
| Normalised email (lower, trim, `+tag` removed) | **Yes** | Person-level, stable |
| GA4 client id captured by the CRM form | **Yes** | Links the browsing history to the lead |
| Role mailbox (`financeiro@`, `contato@` …) | No | Identifies a team, not a person |
| Phone | No | Shared lines collide (see the ablation below) |
| Company domain | No (account key) | Identifies a company: see `dim_accounts` |

**Algorithm.** Connected components by **minimum-label propagation**, in SQL
([`connected_components`](../warehouse/dbt/macros/connected_components.sql)):
- every node starts with its own label;
- each round, a node takes the smallest label among itself and its neighbours;
- the rounds are unrolled as CTEs (default 8);
- a singular test fails the build if the last round still changed any label, so the graph is
  proven converged, not assumed.

`person_id` is a hash of the component's smallest node.

**Accounts are a separate key.** A subscription belongs to a company. `dim_accounts` matches it
by **company domain**, then by a contact's billing email. Free-mail domains never form an account.
The account's first contact is credited with the conversion, which is exact in this world (one
lead per company) and documented as a choice for buying committees.

## Results (full scale, seed 42)

From `mos scorecard`, after the loop has closed (the subscriptions include the launch cohort's):

| Check | Result |
|---|---|
| Lead records → person | **precision 100.0% · recall 100.0%** (2,810 same-person pairs) |
| GA4 cookies → contact | primary device **99.5%** · second device **0.0%** (see limits) |
| Subscriptions → right contact | **99.5%** (4,398 / 4,422), vs **74.6%** with a naive `billing_email = lead email` join |
| Conversion label vs truth | 44,753 / 44,759 history leads; the other 6 are customers whose subscription is in quarantine |

The remaining gaps are all explained, and the scorecard counts each one:
- **24 subscriptions** whose lead records broke their contract (in quarantine) have no contact to
  attach to. Those leads are lost to the customer record until the source is fixed.
- **0.5% of primary-device cookies**: same cause, the lead record carrying the cookie is in
  quarantine.

## Ablation: what if phone were a merge key?

Phones look like a strong identifier. In this world, **7 numbers are shared by 14 different
people** (switchboards, a reused office line). Adding phone as a key merges nothing new: every
correct phone match is already merged by email. It adds **7 wrong merges**, and pairwise precision
drops from 100% to 99.75%.

A wrong merge is worse than a missed one. It mixes two people's consent, scores and outcomes. So
phone stays an attribute, never a key.

## Known limits (by design)

- **Second devices stay anonymous.** A phone's cookie that never submitted a form shares nothing
  deterministic with the laptop's cookie. The fix is a login (`user_id` in GA4), not a guess. The
  scorecard reports this coverage instead of hiding it.
- **Acquisition channel is 87.7% right.** The misses are not identity errors:
  - organic, referral and direct leads without analytics consent have no cookie, so they are
    `unknown`;
  - paid clicks whose UTMs were stripped look `direct`.

  Both are classic, unavoidable measurement gaps, and they are why L5 measures incrementality with
  a randomised holdout rather than with attribution.
