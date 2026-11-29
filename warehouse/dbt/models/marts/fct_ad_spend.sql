select
    spend_date,
    platform,
    channel,
    campaign_id,
    campaign_name,
    spend_brl,
    impressions,
    clicks
from {{ ref('stg_ads__daily_spend') }}
