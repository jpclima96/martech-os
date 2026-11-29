{#- The identity graph's edges. Nodes are typed strings: `crm:<lead_id>`, `email:<normalised>`,
    `cookie:<ga client id>`. A record connects to the identifiers it carries; two records sharing
    an identifier end up in the same component (= the same person).

    Person-level identifiers only:
      - normalised email (case, whitespace and +tags removed), except role mailboxes
        (financeiro@, contato@ ...), which belong to a team, not a person;
      - GA4 client id captured by the CRM's hidden form field.
    Deliberately NOT used: phone (shared lines collide: measured in docs/identity-resolution.md)
    and company domain (an account key, see dim_accounts). -#}
with leads as (
    select * from {{ ref('stg_crm__leads') }}
),

edges as (
    -- every record is a node, even when it carries no identifier
    select
        'crm:' || lead_id as node_a,
        'crm:' || lead_id as node_b
    from leads
    union all
    select
        'crm:' || lead_id as node_a,
        'email:' || email_normalized as node_b
    from leads
    where email_normalized is not null and not {{ is_role_mailbox('email_normalized') }}
    union all
    select
        'crm:' || lead_id as node_a,
        'cookie:' || ga_client_id as node_b
    from leads
    where ga_client_id is not null
    union all
    select distinct
        'cookie:' || client_id as node_a,
        'cookie:' || client_id as node_b
    from {{ ref('stg_ga4__events') }}
    where client_id is not null
    union all
    select distinct
        'email:' || email_normalized as node_a,
        'email:' || email_normalized as node_b
    from {{ ref('stg_email__events') }}
    where email_normalized is not null
)

select distinct
    node_a,
    node_b
from edges
