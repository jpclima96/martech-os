{#- Point-in-time features: what the stack could know about each lead at its decision moment.

    Every behavioural feature aggregates int_lead_activity rows with event_at < decision_at —
    nothing after the decision can leak into a score made at the decision. A pytest "time travel"
    test proves it: deleting all raw data after a date leaves the features of every lead decided
    before that date unchanged. One row per contact, both cohorts; the label is null for the launch
    cohort (outcomes revealed in Step 4). -#}
with leads as (
    select * from {{ ref('fct_leads') }}
),

activity as (
    select
        activity.*,
        leads.lead_created_at
    from {{ ref('int_lead_activity') }} as activity
    inner join leads
        on
            activity.person_id = leads.person_id
            and activity.event_at < leads.decision_at
),

aggregated as (
    select
        person_id,
        count(distinct session_key) filter (where activity_type = 'page_view') as sessions,
        count(*) filter (where activity_type = 'page_view') as page_views,
        cast(sum(engagement_time_msec) / 1000 as bigint) as engagement_seconds,
        count(*) filter (where activity_type = 'page_view' and detail = '/precos')
            as pricing_page_views,
        count(distinct {{ local_date('event_at') }}) filter (where activity_type = 'page_view')
            as days_active,
        greatest(
            date_diff(
                'day',
                min(event_at) filter (where activity_type = 'page_view'),
                min(lead_created_at)
            ),
            0
        ) as first_seen_days_before_lead,
        count(*) filter (where activity_type = 'email_opened') as emails_opened,
        count(*) filter (where activity_type = 'email_clicked') as emails_clicked,
        bool_or(activity_type = 'email_clicked' and detail = '/precos') as clicked_pricing,
        bool_or(activity_type = 'demo_booked') as booked_demo,
        bool_or(activity_type = 'trial_started') as started_trial,
        count(*) filter (where activity_type = 'form_fill') - 1 as repeat_form_fills
    from activity
    group by person_id
)

select
    leads.person_id,
    leads.lead_id,
    leads.cohort,
    leads.lead_date,
    leads.lead_created_at,
    leads.decision_at,
    leads.form_id,
    leads.company_size,
    leads.role,
    leads.acquisition_channel_group,
    coalesce(aggregated.sessions, 0) as sessions,
    coalesce(aggregated.page_views, 0) as page_views,
    coalesce(aggregated.engagement_seconds, 0) as engagement_seconds,
    coalesce(aggregated.pricing_page_views, 0) as pricing_page_views,
    coalesce(aggregated.days_active, 0) as days_active,
    coalesce(aggregated.first_seen_days_before_lead, 0) as first_seen_days_before_lead,
    coalesce(aggregated.emails_opened, 0) as emails_opened,
    coalesce(aggregated.emails_clicked, 0) as emails_clicked,
    coalesce(aggregated.clicked_pricing, false) as clicked_pricing,
    coalesce(aggregated.booked_demo, false) as booked_demo,
    coalesce(aggregated.started_trial, false) as started_trial,
    greatest(coalesce(aggregated.repeat_form_fills, 0), 0) as repeat_form_fills,
    leads.converted_60d as label_converted_60d
from leads
left join aggregated on leads.person_id = aggregated.person_id
