{#- One row per lead record created by the CRM. The CRM does not deduplicate people: the same
    person filling a second form is a second lead. Identity resolution happens downstream. -#}
with source as (
    select *
    from {{ source('raw', 'crm_events') }}
    where event = 'lead_created'
    qualify row_number() over (partition by event_id order by received_at) = 1
),

leads as (
    select
        properties ->> 'lead_id' as lead_id,
        event_id,
        event_time as lead_created_at,
        properties ->> 'email' as email_raw,
        {{ normalize_email("properties ->> 'email'") }} as email_normalized,
        properties ->> 'first_name' as first_name,
        properties ->> 'last_name' as last_name,
        properties ->> 'phone' as phone_raw,
        {{ normalize_phone("properties ->> 'phone'") }} as phone_digits,
        properties ->> 'company_name' as company_name,
        lower(trim(properties ->> 'company_domain')) as company_domain,
        properties ->> 'company_size' as company_size,
        properties ->> 'role' as role,
        properties ->> 'form_id' as form_id,
        properties ->> 'page_url' as page_url,
        properties ->> 'ga_client_id' as ga_client_id,
        properties ->> 'utm_source' as utm_source_raw,
        properties ->> 'utm_medium' as utm_medium_raw,
        properties ->> 'utm_campaign' as utm_campaign,
        properties ->> 'utm_content' as utm_content,
        properties ->> 'utm_term' as utm_term,
        cast(properties ->> 'consent_marketing' as boolean) as consent_marketing,
        cast(properties ->> 'consent_captured_at' as timestamptz) as consent_captured_at
    from source
),

canonical as (
    select
        *,
        {{ canonical_utm('utm_source', 'utm_source_raw') }} as utm_source,
        {{ canonical_utm('utm_medium', 'utm_medium_raw') }} as utm_medium
    from leads
)

select
    *,
    {{ utm_status('utm_source_raw', 'utm_source') }} as utm_source_status,
    {{ utm_status('utm_medium_raw', 'utm_medium') }} as utm_medium_status
from canonical
