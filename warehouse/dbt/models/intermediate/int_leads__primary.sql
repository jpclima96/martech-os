{#- Each lead record with its person, and which one is the person's first (primary) lead. -#}
with leads as (
    select
        leads.*,
        person_map.person_id
    from {{ ref('stg_crm__leads') }} as leads
    inner join {{ ref('int_identity__person_map') }} as person_map
        on person_map.node = 'crm:' || leads.lead_id
)

select
    *,
    row_number() over (partition by person_id order by lead_created_at, lead_id) = 1 as is_primary,
    count(*) over (partition by person_id) as person_lead_count
from leads
