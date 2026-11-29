{#- First-touch acquisition of each GA4 client id, as GA4 records it (user-scoped
    traffic_source). Used to attribute leads that arrive without UTMs (organic, referral, direct). -#}
with clients as (
    select
        client_id,
        min(event_at) as first_seen_at,
        arg_min(first_touch_source_raw, event_at) as first_touch_source_raw,
        arg_min(first_touch_medium_raw, event_at) as first_touch_medium,
        arg_min(first_touch_campaign, event_at) as first_touch_campaign
    from {{ ref('stg_ga4__events') }}
    where client_id is not null
    group by client_id
),

ad_campaigns as (
    select distinct
        campaign_name,
        channel
    from {{ ref('stg_ads__daily_spend') }}
)

select
    clients.*,
    coalesce(
        {{ channel_from_source_medium(
            canonical_utm('utm_source', 'clients.first_touch_source_raw'),
            canonical_utm('utm_medium', 'clients.first_touch_medium')
        ) }},
        ad_campaigns.channel,
        {{ channel_from_source_medium(
            'clients.first_touch_source_raw', 'clients.first_touch_medium'
        ) }},
        'unknown'
    ) as first_touch_channel
from clients
left join ad_campaigns on clients.first_touch_campaign = ad_campaigns.campaign_name
