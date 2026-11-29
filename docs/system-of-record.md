# System-of-record matrix

> Article pitfall: *"No owner for the handoffs."* Every field of the customer record has exactly one
> system that owns it, and one rule for when sources disagree.

The same rules live in the dbt project as `meta.system_of_record` on each column of
[`marts/_marts.yml`](../warehouse/dbt/models/marts/_marts.yml), so the published dbt docs show them
next to the data.

## Contacts (`marts.dim_contacts`)

| Field | Owner | Survivorship rule when records disagree |
|---|---|---|
| `person_id` | identity graph (L2) | Connected component of the identity graph; stable hash of its smallest node |
| `email` | CRM | Normalised email of the person's **first** lead |
| `emails` | CRM | Every normalised email across the person's lead records |
| `first_name`, `last_name`, `phone`, `company_name`, `company_domain` | CRM | **Latest non-null** value across lead records |
| `company_size`, `role` | CRM | Latest value (required fields, never null) |
| `ga_client_ids` | GA4, via the CRM's hidden form field | Every cookie resolved to the person |
| `acquisition_channel` | CRM UTMs, then GA4 | Form UTMs (mapped to the vocabulary) → the ad campaign they name → GA4 first touch of the captured cookie → `unknown` |
| `consent_marketing` | CRM | **Latest explicit choice** — a form submitted without a recorded choice does not erase an earlier one |
| `unsubscribed_at` | ESP | First unsubscribe event; it **revokes** consent regardless of the CRM |
| `can_receive_marketing` | derived | `consent_marketing = true` and no unsubscribe — the gate L4 must apply before any send |

## Accounts (`marts.dim_accounts`)

| Field | Owner | Rule |
|---|---|---|
| `account_domain` | CRM | Company domain from the lead form; free-mail domains never form an account |
| `subscription_id`, `plan`, `mrr_brl`, `subscription_started_at` | Billing | Billing is the only source of revenue truth; matched to the account by company domain, then by a contact's billing email |
| `first_contact_person_id` | derived | Earliest lead of the account — credited with the account's conversion |

## Leads (`marts.fct_leads`)

| Field | Owner | Rule |
|---|---|---|
| `lead_created_at`, `form_id`, `company_size`, `role` | CRM | The person's first (primary) lead |
| `decision_at` | business calendar | `lead_created_at + decision_after_days` (dbt var) |
| `cohort` | business calendar | `launch` from `launch_starts_at` (dbt var), else `history` |
| `converted_60d`, `converted_at`, `plan`, `mrr_brl` | Billing | Subscription within `conversion_window_days` of the lead; **history cohort only** until the response phase |
| `is_eligible_for_nurture` | CRM + ESP | Consent at the lead and no unsubscribe before `decision_at` |

## What no system owns (and why it matters)

- **A second device.** Without a login, nothing ties a phone's cookie to the laptop's: those cookies
  stay anonymous. `mos scorecard` reports this gap instead of hiding it.
- **Leads lost to quarantine.** A lead record that broke its contract is in `raw.quarantine`, not in
  the customer record, until someone fixes it at the source. The scorecard counts them.
