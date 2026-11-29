{#- Monthly funnel by channel: spend → sessions → leads → (history) customers. -#}
with spend as (
    select
        date_trunc('month', spend_date) as month,
        channel,
        cast(sum(spend_brl) as decimal(14, 2)) as spend_brl,
        cast(sum(clicks) as bigint) as ad_clicks
    from {{ ref('fct_ad_spend') }}
    group by all
),

sessions as (
    select
        date_trunc('month', session_date) as month,
        channel,
        count(*) as sessions
    from {{ ref('fct_sessions') }}
    group by all
),

leads as (
    select
        date_trunc('month', lead_date) as month,
        acquisition_channel as channel,
        count(*) as leads,
        count(*) filter (where converted_60d) as customers_60d,
        count(*) filter (where cohort = 'history') as history_leads
    from {{ ref('fct_leads') }}
    group by all
),

spine as (
    select
        month,
        channel
    from spend
    union
    select
        month,
        channel
    from sessions
    union
    select
        month,
        channel
    from leads
)

select
    cast(spine.month as date) as month,
    spine.channel,
    {{ channel_group('spine.channel') }} as channel_group,
    cast(coalesce(spend.spend_brl, 0) as decimal(14, 2)) as spend_brl,
    coalesce(spend.ad_clicks, 0) as ad_clicks,
    coalesce(sessions.sessions, 0) as sessions,
    coalesce(leads.leads, 0) as leads,
    coalesce(leads.customers_60d, 0) as customers_60d,
    cast(spend.spend_brl / nullif(leads.leads, 0) as decimal(12, 2)) as cost_per_lead_brl,
    round(leads.customers_60d / nullif(leads.history_leads, 0), 4) as conversion_rate_60d
from spine
left join spend on spine.month = spend.month and spine.channel = spend.channel
left join sessions on spine.month = sessions.month and spine.channel = sessions.channel
left join leads on spine.month = leads.month and spine.channel = leads.channel
