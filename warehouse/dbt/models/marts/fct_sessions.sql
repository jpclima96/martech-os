{#- Human web sessions (bots removed), linked to a person when the cookie was resolved. -#}
select
    sessions.session_key,
    sessions.client_id,
    person_map.person_id,
    contacts.person_id is not null as is_known_contact,
    sessions.session_number,
    sessions.session_started_at,
    {{ local_date('sessions.session_started_at') }} as session_date,
    sessions.channel,
    {{ channel_group('sessions.channel') }} as channel_group,
    sessions.landing_page,
    sessions.page_views,
    sessions.engagement_time_msec,
    sessions.generated_lead,
    sessions.device_category,
    sessions.geo_city
from {{ ref('int_ga4__sessions') }} as sessions
left join {{ ref('int_identity__person_map') }} as person_map
    on person_map.node = 'cookie:' || sessions.client_id
left join {{ ref('dim_contacts') }} as contacts on person_map.person_id = contacts.person_id
where not sessions.is_bot
