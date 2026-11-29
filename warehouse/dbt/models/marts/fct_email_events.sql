{#- ESP events, deduplicated, linked to the contact through the normalised address. -#}
select
    email.event_id,
    person_map.person_id,
    email.email_event,
    email.event_time,
    email.message_id,
    email.campaign_id,
    email.list_name,
    email.clicked_url
from {{ ref('stg_email__events') }} as email
left join {{ ref('int_identity__person_map') }} as person_map
    on person_map.node = 'email:' || email.email_normalized
