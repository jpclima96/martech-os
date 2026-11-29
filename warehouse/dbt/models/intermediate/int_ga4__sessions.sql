{#- One row per GA4 session (client id + ga_session_id), with the bot flag and the session's
    channel. Cookieless hits (no analytics consent) carry no client id and cannot be sessionised. -#}
with events as (
    select * from {{ ref('stg_ga4__events') }}
    where client_id is not null
),

ad_campaigns as (
    select distinct
        campaign_name,
        channel
    from {{ ref('stg_ads__daily_spend') }}
),

sessions as (
    select
        client_id || '-' || ga_session_id as session_key,
        client_id,
        ga_session_id,
        min(ga_session_number) as session_number,
        min(event_at) as session_started_at,
        max(event_at) as session_ended_at,
        count(*) filter (where event_name = 'page_view') as page_views,
        cast(coalesce(sum(engagement_time_msec), 0) as bigint) as engagement_time_msec,
        (
            epoch(max(event_at) filter (where event_name = 'page_view'))
            - epoch(min(event_at) filter (where event_name = 'page_view'))
        ) / nullif(count(*) filter (where event_name = 'page_view') - 1, 0) as seconds_per_page,
        arg_min(page_location, event_at) filter (where event_name = 'page_view') as landing_page,
        arg_min(page_referrer, event_at) filter (where event_name = 'page_view') as referrer,
        arg_min(utm_source_raw, event_at) filter (where event_name = 'page_view') as utm_source_raw,
        arg_min(utm_medium_raw, event_at) filter (where event_name = 'page_view') as utm_medium_raw,
        arg_min(utm_campaign, event_at) filter (where event_name = 'page_view') as utm_campaign,
        bool_or(event_name = 'generate_lead') as generated_lead,
        any_value(device_category) as device_category,
        any_value(geo_city) as geo_city
    from events
    group by client_id, ga_session_id
),

classified as (
    select
        sessions.*,
        {{ canonical_utm('utm_source', 'utm_source_raw') }} as utm_source,
        {{ canonical_utm('utm_medium', 'utm_medium_raw') }} as utm_medium
    from sessions
)

select
    classified.*,
    -- Bot heuristic: several pages at machine speed with no engagement. Measured against the
    -- planted bots by `mos scorecard`.
    coalesce(
        classified.page_views >= 5
        and classified.seconds_per_page < 5
        and classified.engagement_time_msec = 0,
        false
    ) as is_bot,
    coalesce(
        {{ channel_from_source_medium('classified.utm_source', 'classified.utm_medium') }},
        ad_campaigns.channel,
        case when nullif(trim(classified.utm_source_raw), '') is not null then 'unknown' end,
        case
            when classified.referrer is null then 'direct'
            when classified.referrer like '%google.%' then 'organic_search'
            else 'referral'
        end
    ) as channel
from classified
left join ad_campaigns on classified.utm_campaign = ad_campaigns.campaign_name
