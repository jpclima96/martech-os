{#- One row per company (account), keyed by its domain. B2B billing is account-level: a
    subscription belongs to the company, and is matched by company domain first, then by the
    billing email of a known contact. In this world each company has one lead, so the account's
    first contact is credited with its conversion (docs/identity-resolution.md). -#}
with contacts as (
    select * from {{ ref('dim_contacts') }}
    where company_domain is not null and not {{ is_free_email_domain('company_domain') }}
),

accounts as (
    select
        company_domain as account_domain,
        arg_min(company_name, first_lead_at) as company_name,
        arg_min(person_id, first_lead_at) as first_contact_person_id,
        min(first_lead_at) as first_lead_at,
        count(*) as contacts
    from contacts
    group by company_domain
),

subscriptions as (
    select * from {{ ref('stg_billing__subscriptions') }}
),

by_email as (
    select
        email_node.node_value as billing_email,
        contacts.company_domain as account_domain
    from {{ ref('int_identity__person_map') }} as email_node
    inner join contacts on email_node.person_id = contacts.person_id
    where email_node.node_type = 'email'
),

linked as (
    select
        subscriptions.*,
        coalesce(domain_match.account_domain, by_email.account_domain) as account_domain,
        case
            when domain_match.account_domain is not null then 'company_domain'
            when by_email.account_domain is not null then 'billing_email'
        end as link_method
    from subscriptions
    left join accounts as domain_match
        on subscriptions.company_domain = domain_match.account_domain
    left join by_email on subscriptions.billing_email_normalized = by_email.billing_email
    qualify row_number() over (
        partition by subscriptions.subscription_id order by link_method nulls last
    ) = 1
)

select
    accounts.*,
    linked.subscription_id,
    linked.billing_account_id,
    linked.subscription_started_at,
    linked.plan,
    linked.mrr_brl,
    linked.billing_email_normalized as billing_email,
    linked.link_method,
    linked.subscription_id is not null as is_customer
from accounts
left join linked on accounts.account_domain = linked.account_domain
qualify row_number() over (
    partition by accounts.account_domain order by linked.subscription_started_at nulls last
) = 1
