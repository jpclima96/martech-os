select
    properties ->> 'lead_id' as lead_id,
    event_id,
    event_time as booked_at,
    cast(properties ->> 'meeting_at' as timestamptz) as meeting_at
from {{ source('raw', 'crm_events') }}
where event = 'demo_booked'
qualify row_number() over (partition by event_id order by received_at) = 1
