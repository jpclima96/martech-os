{#- One row per contact: the unit L3 scores, L4 randomises and L5 measures.

    decision_at is when the stack acts on the lead (lead + `decision_after_days`): features must be
    computed from data before it. converted_60d is the outcome: a subscription started within
    `conversion_window_days` of the lead. For the history cohort it is always known. For the launch
    cohort it is unknown (null) until the delivery with what happened after the decision — the
    response phase — has been loaded: a launch lead without a subscription *before* that delivery
    is not a non-buyer, just not observed yet. -#}
with contacts as (
    select * from {{ ref('dim_contacts') }}
),

accounts as (
    select * from {{ ref('dim_accounts') }}
),

primary_lead as (
    select * from {{ ref('int_leads__primary') }}
    where is_primary
),

deliveries as (
    select coalesce(bool_or(phase = 'response'), false) as response_loaded
    from {{ ref('stg_landing__deliveries') }}
)

select
    contacts.person_id,
    contacts.primary_lead_id as lead_id,
    contacts.first_lead_at as lead_created_at,
    contacts.first_lead_at + interval '{{ var("decision_after_days") }} days' as decision_at,
    case
        when contacts.first_lead_at >= cast('{{ var("launch_starts_at") }}' as timestamptz)
            then 'launch'
        else 'history'
    end as cohort,
    {{ local_date('contacts.first_lead_at') }} as lead_date,
    primary_lead.form_id,
    primary_lead.company_size,
    primary_lead.role,
    contacts.acquisition_channel,
    contacts.acquisition_channel_group,
    primary_lead.consent_marketing as consent_at_lead,
    coalesce(
        contacts.unsubscribed_at
        < contacts.first_lead_at + interval '{{ var("decision_after_days") }} days',
        false
    ) as unsubscribed_before_decision,
    coalesce(primary_lead.consent_marketing, false)
    and not coalesce(
        contacts.unsubscribed_at
        < contacts.first_lead_at + interval '{{ var("decision_after_days") }} days',
        false
    ) as is_eligible_for_nurture,
    accounts.account_domain,
    case
        when
            contacts.first_lead_at >= cast('{{ var("launch_starts_at") }}' as timestamptz)
            and not deliveries.response_loaded
            then null
        else coalesce(
            accounts.subscription_started_at
            between contacts.first_lead_at
            and contacts.first_lead_at + interval '{{ var("conversion_window_days") }} days',
            false
        )
    end as converted_60d,
    accounts.subscription_started_at as converted_at,
    accounts.plan,
    accounts.mrr_brl
from contacts
cross join deliveries
inner join primary_lead on contacts.primary_lead_id = primary_lead.lead_id
left join accounts
    on
        contacts.company_domain = accounts.account_domain
        and contacts.person_id = accounts.first_contact_person_id
