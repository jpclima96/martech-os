select
    properties ->> 'lead_id' as lead_id,
    event_id,
    event_time as trial_started_at,
    properties ->> 'trial_account_id' as trial_account_id,
    properties ->> 'plan_interest' as plan_interest
from {{ source('raw', 'crm_events') }}
where event = 'trial_started'
qualify row_number() over (partition by event_id order by received_at) = 1
