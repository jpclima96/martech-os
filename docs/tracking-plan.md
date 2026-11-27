# Tracking plan

> **Generated** from [`tracking/tracking_plan.yaml`](../tracking/tracking_plan.yaml) by `mos contracts docs` — do not edit by hand. CI fails if this file drifts from the plan.

**Client:** CaixaFlow (fictional) — financial management SaaS for small and medium businesses  
**Plan version:** 1.0.0 · **Owner:** agency-data-team  
**Scope:** 5 sources · 13 events · 72 fields (9 flagged as PII 🔒)

## Sources

| Source | System | Format | Owner | Landing | PII allowed |
|---|---|---|---|---|---|
| `ga4` | Google Analytics 4 — daily BigQuery export | ga4_export | web-analytics | `ga4/events_YYYYMMDD.jsonl.gz (one file per export day)` | **no** |
| `crm` | CRM — lead management (webhook stream) | contract_events | sales-ops | `crm/received_YYYY-MM.jsonl.gz` | yes |
| `email` | Email service provider — event webhooks | contract_events | lifecycle-marketing | `email/received_YYYY-MM.jsonl.gz` | yes |
| `billing` | Billing platform — subscription webhooks | contract_events | finance-ops | `billing/received_YYYY-MM.jsonl.gz` | yes |
| `ads` | Ad platforms (Meta, Google, LinkedIn) — daily campaign export | csv | paid-media | `ads/<platform>_YYYY-MM.csv` | **no** |

## Contract envelope (CRM, email, billing)

Every contract event shares the same envelope; `properties` is typed per event below.

| Field | Type | Rule |
|---|---|---|
| `event_id` | string | unique per event; duplicates are deduplicated in L2 |
| `event` | string | must match the event name |
| `event_time` | date-time | when it happened (UTC) |
| `received_at` | date-time | when the collector received it (UTC) |
| `source` | string | must match the source |
| `schema` | string | `<source>/<event>/<version>` — the contract in force |
| `properties` | object | strict: undeclared properties are rejected |

## GA4 events (`ga4`)

### `first_visit` · v1-0-0

First session of a GA4 client id (cookie) on the site.

Contract: [`ga4/first_visit/1-0-0.json`](../tracking/contracts/ga4/first_visit/1-0-0.json)

| Param | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `page_location` | string | yes |  |  | Full URL of the landing page. |
| `ga_session_id` | integer | yes |  |  |  |
| `ga_session_number` | integer | yes |  |  |  |

### `session_start` · v1-0-0

Start of a session.

Contract: [`ga4/session_start/1-0-0.json`](../tracking/contracts/ga4/session_start/1-0-0.json)

| Param | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `page_location` | string | yes |  |  |  |
| `ga_session_id` | integer | yes |  |  |  |
| `ga_session_number` | integer | yes |  |  |  |

### `page_view` · v1-0-0

A page was viewed. Landing pages keep their UTM query string in page_location.

Contract: [`ga4/page_view/1-0-0.json`](../tracking/contracts/ga4/page_view/1-0-0.json)

| Param | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `page_location` | string | yes |  |  |  |
| `page_title` | string |  |  |  |  |
| `page_referrer` | string |  |  |  |  |
| `ga_session_id` | integer | yes |  |  |  |
| `ga_session_number` | integer | yes |  |  |  |
| `engagement_time_msec` | integer |  |  |  |  |

### `generate_lead` · v1-0-0

A lead form was submitted. Carries NO personal data — the email goes to the CRM, which receives the GA4 client id through a hidden form field.

Contract: [`ga4/generate_lead/1-0-0.json`](../tracking/contracts/ga4/generate_lead/1-0-0.json)

| Param | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | string | yes |  | `ebook` · `newsletter` · `demo_request` · `free_trial` |  |
| `page_location` | string | yes |  |  |  |
| `ga_session_id` | integer | yes |  |  |  |
| `ga_session_number` | integer | yes |  |  |  |

## CRM events (`crm`)

### `lead_created` · v1-0-0 · consent: **marketing**

A form submission created a lead in the CRM (the CRM does not deduplicate).

Contract: [`crm/lead_created/1-0-0.json`](../tracking/contracts/crm/lead_created/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `lead_id` | string | yes |  |  |  |
| `email` | string | yes | 🔒 | format `email` | As typed by the visitor — not normalised. |
| `first_name` | string |  | 🔒 |  |  |
| `last_name` | string |  | 🔒 |  |  |
| `phone` | string |  | 🔒 |  |  |
| `company_name` | string |  |  |  |  |
| `company_domain` | string |  |  |  |  |
| `company_size` | string | yes |  | `1-9` · `10-49` · `50-249` · `250+` |  |
| `role` | string | yes |  | `owner` · `finance` · `accounting` · `operations` · `other` |  |
| `form_id` | string | yes |  | `ebook` · `newsletter` · `demo_request` · `free_trial` |  |
| `page_url` | string |  |  |  |  |
| `ga_client_id` | string |  |  |  | GA4 client id from the _ga cookie (hidden field). Null when analytics consent was denied. |
| `utm_source` | string |  |  |  | Hidden field; raw value as tagged. |
| `utm_medium` | string |  |  |  | Hidden field; raw value as tagged. |
| `utm_campaign` | string |  |  |  |  |
| `utm_content` | string |  |  |  |  |
| `utm_term` | string |  |  |  |  |
| `consent_marketing` | boolean |  |  |  | Marketing consent from the form checkbox. Null when no choice was recorded. |
| `consent_captured_at` | date-time |  |  |  |  |

### `demo_booked` · v1-0-0

The lead booked a product demo with sales.

Contract: [`crm/demo_booked/1-0-0.json`](../tracking/contracts/crm/demo_booked/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `lead_id` | string | yes |  |  |  |
| `meeting_at` | date-time | yes |  |  |  |

### `trial_started` · v1-0-0

The lead started a free trial.

Contract: [`crm/trial_started/1-0-0.json`](../tracking/contracts/crm/trial_started/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `lead_id` | string | yes |  |  |  |
| `trial_account_id` | string | yes |  |  |  |
| `plan_interest` | string |  |  | `starter` · `pro` · `business` |  |

## Email events (`email`)

### `email_sent` · v1-0-0 · consent: **marketing**

The ESP sent a message to a contact.

Contract: [`email/email_sent/1-0-0.json`](../tracking/contracts/email/email_sent/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `message_id` | string | yes |  |  |  |
| `campaign_id` | string | yes |  |  |  |
| `list` | string | yes |  | `onboarding` · `newsletter` · `nurture` |  |
| `email` | string | yes | 🔒 | format `email` |  |

### `email_opened` · v1-0-0

The contact opened a message.

Contract: [`email/email_opened/1-0-0.json`](../tracking/contracts/email/email_opened/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `message_id` | string | yes |  |  |  |
| `campaign_id` | string | yes |  |  |  |
| `list` | string | yes |  | `onboarding` · `newsletter` · `nurture` |  |
| `email` | string | yes | 🔒 | format `email` |  |

### `email_clicked` · v1-0-0

The contact clicked a link in a message.

Contract: [`email/email_clicked/1-0-0.json`](../tracking/contracts/email/email_clicked/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `message_id` | string | yes |  |  |  |
| `campaign_id` | string | yes |  |  |  |
| `list` | string | yes |  | `onboarding` · `newsletter` · `nurture` |  |
| `email` | string | yes | 🔒 | format `email` |  |
| `url` | string | yes |  |  |  |

### `email_unsubscribed` · v1-0-0 · consent: **marketing**

The contact unsubscribed from a list.

Contract: [`email/email_unsubscribed/1-0-0.json`](../tracking/contracts/email/email_unsubscribed/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `message_id` | string | yes |  |  |  |
| `campaign_id` | string | yes |  |  |  |
| `list` | string | yes |  | `onboarding` · `newsletter` · `nurture` |  |
| `email` | string | yes | 🔒 | format `email` |  |

## Billing events (`billing`)

### `subscription_started` · v1-0-0

A paid subscription started — the conversion this stack exists to grow.

Contract: [`billing/subscription_started/1-0-0.json`](../tracking/contracts/billing/subscription_started/1-0-0.json)

| Property | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `subscription_id` | string | yes |  |  |  |
| `account_id` | string | yes |  |  |  |
| `billing_email` | string | yes | 🔒 | format `email` | May differ from the lead email (finance team or a personal address). |
| `company_domain` | string |  |  |  |  |
| `plan` | string | yes |  | `starter` · `pro` · `business` |  |
| `mrr_brl` | number | yes |  | ≥ 0 |  |
| `currency` | string | yes |  | `BRL` |  |

## Ads export (`ads`)

### `daily_spend` · v1-0-0

One row per platform, campaign and day. Spend in BRL.

Contract: [`ads/daily_spend/1-0-0.json`](../tracking/contracts/ads/daily_spend/1-0-0.json)

| Column | Type | Required | PII | Rules | Description |
|---|---|---|---|---|---|
| `date` | date | yes |  |  |  |
| `platform` | string | yes |  | `meta` · `google` · `linkedin` |  |
| `campaign_id` | string | yes |  |  |  |
| `campaign_name` | string | yes |  |  |  |
| `spend` | number | yes |  | ≥ 0 |  |
| `impressions` | integer | yes |  | ≥ 0 |  |
| `clicks` | integer | yes |  | ≥ 0 |  |
| `currency` | string | yes |  | `BRL` |  |
