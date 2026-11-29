select
    properties ->> 'subscription_id' as subscription_id,
    event_id,
    event_time as subscription_started_at,
    properties ->> 'account_id' as billing_account_id,
    properties ->> 'billing_email' as billing_email_raw,
    {{ normalize_email("properties ->> 'billing_email'") }} as billing_email_normalized,
    lower(trim(properties ->> 'company_domain')) as company_domain,
    properties ->> 'plan' as plan,
    cast(properties ->> 'mrr_brl' as decimal(12, 2)) as mrr_brl,
    properties ->> 'currency' as currency
from {{ source('raw', 'billing_events') }}
qualify row_number() over (partition by event_id order by received_at) = 1
