{#- The launch experiment, one row per launch lead: the arm L4 assigned, the stratum it was
    randomised in, its decision-time score and pre-decision behaviour (covariates for variance
    reduction) and the outcome — null until the response delivery is loaded. The table L5 analyses. -#}
with assignments as (
    select * from {{ source('activation', 'assignments') }}
),

leads as (
    select * from {{ ref('fct_leads') }}
    where cohort = 'launch'
),

features as (
    select * from {{ ref('fct_lead_features') }}
)

select
    leads.person_id,
    leads.lead_id,
    assignments.experiment,
    coalesce(assignments.arm, 'not_assigned') as arm,
    assignments.stratum,
    assignments.score,
    cast(assignments.decile as integer) as score_decile,
    assignments.assigned_at,
    leads.decision_at,
    leads.is_eligible_for_nurture,
    leads.form_id,
    leads.acquisition_channel_group,
    features.sessions as pre_sessions,
    features.pricing_page_views as pre_pricing_page_views,
    features.emails_opened as pre_emails_opened,
    features.started_trial as pre_started_trial,
    features.booked_demo as pre_booked_demo,
    leads.converted_60d,
    leads.converted_at,
    leads.mrr_brl
from leads
left join assignments on leads.lead_id = assignments.lead_id
left join features on leads.person_id = features.person_id
