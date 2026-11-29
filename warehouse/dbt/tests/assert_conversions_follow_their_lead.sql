-- A subscription credited to a lead must start after that lead was created.
select
    person_id,
    lead_created_at,
    converted_at
from {{ ref('fct_leads') }}
where converted_60d and converted_at <= lead_created_at
