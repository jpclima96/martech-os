select leads.lead_id
from {{ ref('stg_crm__leads') }} as leads
left join {{ ref('int_identity__person_map') }} as person_map
    on person_map.node = 'crm:' || leads.lead_id
where person_map.person_id is null
