-- A launch-cohort outcome may only exist once the response delivery has been loaded: before it,
-- an outcome would mean data from after the decision leaked into the decision-time warehouse.
select
    leads.person_id,
    leads.converted_60d,
    leads.converted_at
from {{ ref('fct_leads') }} as leads
where
    leads.cohort = 'launch'
    and (leads.converted_60d is not null or leads.converted_at is not null)
    and not exists (
        select 1 from {{ ref('stg_landing__deliveries') }} as deliveries
        where deliveries.phase = 'response'
    )
