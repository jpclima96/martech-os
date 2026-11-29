{#- Everything a contact did, as one stream: page views (through their resolved cookies), email
    events, demos, trials and form fills. Each row carries its own timestamp, so features can be cut
    at any moment — fct_lead_features cuts at the decision moment. -#}
with contacts as (
    select
        person_id,
        lead_id
    from {{ ref('int_leads__primary') }}
),

page_views as (
    select
        person_map.person_id,
        events.event_at,
        'page_view' as activity_type,
        regexp_extract(events.page_location, '^https?://[^/]+(/[^?#]*)', 1) as detail,
        events.client_id || '-' || events.ga_session_id as session_key,
        coalesce(events.engagement_time_msec, 0) as engagement_time_msec
    from {{ ref('stg_ga4__events') }} as events
    inner join {{ ref('int_identity__person_map') }} as person_map
        on person_map.node = 'cookie:' || events.client_id
    where
        events.event_name = 'page_view'
        and person_map.person_id in (select contacts.person_id from contacts)
),

emails as (
    select
        person_map.person_id,
        emails.event_time as event_at,
        'email_' || emails.email_event as activity_type,
        regexp_extract(emails.clicked_url, '^https?://[^/]+(/[^?#]*)', 1) as detail,
        null as session_key,
        0 as engagement_time_msec
    from {{ ref('stg_email__events') }} as emails
    inner join {{ ref('int_identity__person_map') }} as person_map
        on person_map.node = 'email:' || emails.email_normalized
    where person_map.person_id in (select contacts.person_id from contacts)
),

demos as (
    select
        contacts.person_id,
        demos.booked_at as event_at,
        'demo_booked' as activity_type,
        null as detail,
        null as session_key,
        0 as engagement_time_msec
    from {{ ref('stg_crm__demos') }} as demos
    inner join contacts on demos.lead_id = contacts.lead_id
),

trials as (
    select
        contacts.person_id,
        trials.trial_started_at as event_at,
        'trial_started' as activity_type,
        trials.plan_interest as detail,
        null as session_key,
        0 as engagement_time_msec
    from {{ ref('stg_crm__trials') }} as trials
    inner join contacts on trials.lead_id = contacts.lead_id
),

form_fills as (
    select
        person_id,
        lead_created_at as event_at,
        'form_fill' as activity_type,
        form_id as detail,
        null as session_key,
        0 as engagement_time_msec
    from {{ ref('int_leads__primary') }}
)

select * from page_views
union all
select * from emails
union all
select * from demos
union all
select * from trials
union all
select * from form_fills
