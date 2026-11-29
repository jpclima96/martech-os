-- No outcome may exist for the launch cohort before the response phase: a label here would mean
-- outcome data leaked into the decision-time data.
select
    person_id,
    converted_60d,
    converted_at
from {{ ref('fct_leads') }}
where cohort = 'launch' and (converted_60d is not null or converted_at is not null)
