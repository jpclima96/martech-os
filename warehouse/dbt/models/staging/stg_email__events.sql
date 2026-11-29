{#- ESP events. Webhooks are retried, so the same event_id can arrive twice: keep the first
    delivery. Late deliveries keep their real event_time. -#}
select
    event_id,
    replace(event, 'email_', '') as email_event,
    event_time,
    received_at,
    properties ->> 'message_id' as message_id,
    properties ->> 'campaign_id' as campaign_id,
    properties ->> 'list' as list_name,
    properties ->> 'email' as email_raw,
    {{ normalize_email("properties ->> 'email'") }} as email_normalized,
    properties ->> 'url' as clicked_url
from {{ source('raw', 'email_events') }}
qualify row_number() over (partition by event_id order by received_at) = 1
