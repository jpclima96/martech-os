# L2 · Customer record (dbt)

> Article: *"Unify and govern one profile per person or account."* Identity resolution *"is the part
> most teams underestimate."*

The dbt project in [`dbt/`](dbt/) runs on DuckDB locally (target `local`). A BigQuery target is
sketched in `profiles.yml`; the GA4 SQL is written against the export's nested shape, so it ports.

## Lineage

```mermaid
flowchart LR
    subgraph RAW["raw (L1)"]
        ga4[(ga4_events)]
        crm[(crm_events)]
        esp[(email_events)]
        bill[(billing_events)]
        ads[(ads_daily_spend)]
    end
    vocab[/seed: utm_vocabulary<br/>generated from tracking/]

    subgraph STG["staging"]
        sga4["stg_ga4__events<br/><i>incremental + lookback</i>"]
        sleads[stg_crm__leads]
        sdemo[stg_crm__demos / trials]
        semail["stg_email__events<br/><i>dedup</i>"]
        sbill[stg_billing__subscriptions]
        sads[stg_ads__daily_spend]
    end

    subgraph INT["intermediate"]
        sess["int_ga4__sessions<br/><i>bot flag · channel</i>"]
        ft[int_ga4__client_first_touch]
        edges[int_identity__edges] --> comp["int_identity__components<br/><i>label propagation</i>"] --> pmap[int_identity__person_map]
        prim[int_leads__primary]
    end

    subgraph MARTS["marts (contracts enforced)"]
        contacts[dim_contacts]
        accounts[dim_accounts]
        leads[fct_leads]
        fsess[fct_sessions]
        femail[fct_email_events]
        spend[fct_ad_spend]
        rpt[rpt_channel_monthly]
    end

    ga4 --> sga4 --> sess & ft & edges
    crm --> sleads & sdemo
    sleads --> edges
    esp --> semail --> edges
    bill --> sbill --> accounts
    ads --> sads --> spend
    vocab --> sleads & sess
    pmap --> prim --> contacts --> accounts --> leads
    ft --> contacts
    sess --> fsess
    semail --> femail
    leads & fsess & spend --> rpt
```

| Layer | Role | Materialisation |
|---|---|---|
| `staging/` | One model per raw source: typed, renamed, deduplicated. No business logic. | views; GA4 incremental |
| `intermediate/` | Sessions and bot filter, GA4 first touch, the identity graph, primary lead per person. | tables |
| `marts/` | The governed customer record: **contracts enforced**, one owner per field (`meta.system_of_record`). | tables |

## What it fixes (and how it is proven)

| Planted problem | Fixed in | Proven by |
|---|---|---|
| Retried webhooks (same `event_id` twice) | staging dedup (`qualify row_number()`) | unique tests + scorecard: removed = planted |
| GA4 rows in a later export | `stg_ga4__events` lookback window | `test_incremental_lookback…` + scorecard |
| Dirty UTMs (`fb`, `Paid-Social`, `facebok`) | seed generated from `tracking/utm_vocabulary.yaml`; `utm_status` kept | dbt unit test + scorecard = trap ledger |
| Bots | `int_ga4__sessions.is_bot` | dbt unit test + scorecard precision/recall |
| One person, many records | identity graph → `person_id` | convergence test + scorecard pairwise precision/recall |
| Billing email ≠ lead email | `dim_accounts` (company domain, then billing email) | scorecard vs a naive email join |
| Outcome leakage into the launch cohort | `fct_leads.converted_60d` null for launch | singular test |

Details: [identity resolution](../docs/identity-resolution.md) ·
[system of record](../docs/system-of-record.md) ·
ADRs [0006](../docs/adr/0006-deterministic-identity-graph.md) and
[0007](../docs/adr/0007-incremental-ga4-with-lookback.md).

## Tests inside dbt

- **Generic tests:** `unique`, `not_null`, `accepted_values`, `relationships` on every key and
  enum.
- **Singular tests:** the identity graph converged; no launch-cohort outcome exists; conversions
  follow their lead; every lead record resolves to a person.
- **Unit tests** (`unit_tests:`): email normalisation and UTM mapping (`stg_crm__leads`), and the
  bot heuristic and session channel (`int_ga4__sessions`).
- **Model contracts** on every mart: column names and types are enforced at build time.
- **Source freshness** on `_loaded_at` (`make dbt`).

## Run it

`mos transform` (part of `make demo`) runs `dbt build --full-refresh`. `make dbt` runs a plain
incremental build plus source freshness. `make docs` generates the dbt docs site into
`warehouse/dbt/target/`.
