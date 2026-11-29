select
    date as spend_date,
    platform,
    {{ platform_channel('platform') }} as channel,
    campaign_id,
    campaign_name,
    spend as spend_brl,
    impressions,
    clicks
from {{ source('raw', 'ads_daily_spend') }}
