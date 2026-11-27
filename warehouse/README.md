# L2 · Customer record (dbt)

> Article: *"Unify and govern one profile per person or account."* Identity resolution *"is the part
> most teams underestimate."*

The dbt project in [`dbt/`](dbt/) runs on DuckDB locally (target `local`); a BigQuery target is
sketched in `profiles.yml` for running the same models in the cloud.

**Planned design (Step 2)**

| Folder | Role |
|---|---|
| `staging/` | One model per raw source: typed, renamed, deduplicated. No business logic. |
| `intermediate/` | Identity resolution: normalised email/phone → identity graph → one `person_id`. |
| `marts/` | `dim_contacts` (golden record), `fct_events`, `fct_leads`, `fct_touchpoints`, `fct_conversions`. |

Plus model contracts, generic and custom tests (e.g. identity-resolution rate), source freshness,
a **system-of-record matrix** (which system owns each field) and a published dbt docs site.

**Today (Step 0):** a single seed, `stack_layers`, describing the stack itself — so `dbt build` and
its tests run in CI from day one.

**Pitfall it guards against:** buying models before fixing data — *"If the same person appears as
three records … every model trained on that data inherits the confusion."*

Run it alone with `make dbt`.
