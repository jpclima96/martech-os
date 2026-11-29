{#- The golden record: one row per person who became a lead. Every field has one owner system
    and a survivorship rule (docs/system-of-record.md). -#}
with leads as (
    select * from {{ ref('int_leads__primary') }}
),

first_touch as (
    select * from {{ ref('int_ga4__client_first_touch') }}
),

ad_campaigns as (
    select distinct
        campaign_name,
        channel
    from {{ ref('stg_ads__daily_spend') }}
),

primary_leads as (
    select
        leads.person_id,
        leads.lead_id as primary_lead_id,
        leads.lead_created_at as first_lead_at,
        leads.email_normalized as email,
        leads.form_id as first_form_id,
        leads.utm_source,
        leads.utm_campaign,
        -- Acquisition channel, in order of trust: the UTMs the form captured, the ad campaign
        -- they name, GA4's first touch for the cookie the form captured, else unknown.
        coalesce(
            {{ channel_from_source_medium('leads.utm_source', 'leads.utm_medium') }},
            ad_campaigns.channel,
            case when leads.utm_source_status = 'unknown' then 'unknown' end,
            first_touch.first_touch_channel,
            'unknown'
        ) as acquisition_channel
    from leads
    left join ad_campaigns on leads.utm_campaign = ad_campaigns.campaign_name
    left join first_touch on leads.ga_client_id = first_touch.client_id
    where leads.is_primary
),

latest_values as (
    -- CRM fields: the most recent non-null value wins.
    select
        person_id,
        arg_max(first_name, lead_created_at) filter (where first_name is not null) as first_name,
        arg_max(last_name, lead_created_at) filter (where last_name is not null) as last_name,
        arg_max(phone_digits, lead_created_at) filter (where phone_digits is not null) as phone,
        arg_max(company_name, lead_created_at) filter (where company_name is not null)
            as company_name,
        arg_max(company_domain, lead_created_at) filter (where company_domain is not null)
            as company_domain,
        arg_max(company_size, lead_created_at) as company_size,
        arg_max(role, lead_created_at) as role,
        -- Consent: the latest explicit choice (a form without a recorded choice changes nothing).
        arg_max(consent_marketing, lead_created_at) filter (where consent_marketing is not null)
            as consent_marketing,
        max(consent_captured_at) as consent_captured_at,
        count(*) as lead_count,
        list(distinct email_normalized order by email_normalized) as emails
    from leads
    group by person_id
),

cookies as (
    select
        person_id,
        list(node_value order by node_value) as ga_client_ids
    from {{ ref('int_identity__person_map') }}
    where node_type = 'cookie'
    group by person_id
),

unsubscribes as (
    select
        person_map.person_id,
        min(email.event_time) as unsubscribed_at
    from {{ ref('stg_email__events') }} as email
    inner join {{ ref('int_identity__person_map') }} as person_map
        on person_map.node = 'email:' || email.email_normalized
    where email.email_event = 'unsubscribed'
    group by person_map.person_id
)

select
    primary_leads.person_id,
    primary_leads.primary_lead_id,
    primary_leads.first_lead_at,
    primary_leads.email,
    latest_values.emails,
    latest_values.first_name,
    latest_values.last_name,
    latest_values.phone,
    latest_values.company_name,
    latest_values.company_domain,
    latest_values.company_size,
    latest_values.role,
    latest_values.lead_count,
    coalesce(cookies.ga_client_ids, []) as ga_client_ids,
    primary_leads.first_form_id,
    primary_leads.acquisition_channel,
    {{ channel_group('primary_leads.acquisition_channel') }} as acquisition_channel_group,
    latest_values.consent_marketing,
    latest_values.consent_captured_at,
    unsubscribes.unsubscribed_at,
    coalesce(latest_values.consent_marketing, false)
    and unsubscribes.unsubscribed_at is null as can_receive_marketing
from primary_leads
inner join latest_values on primary_leads.person_id = latest_values.person_id
left join cookies on primary_leads.person_id = cookies.person_id
left join unsubscribes on primary_leads.person_id = unsubscribes.person_id
