{#- Identity keys. Normalisation is the first identity-resolution rule: the same person types
    "Ana.Lima@X.example", " ana.lima@x.example " and "ana.lima+caixaflow@x.example". -#}

{% macro normalize_email(expr) -%}
    nullif(regexp_replace(lower(trim({{ expr }})), '\+[^@]*@', '@'), '')
{%- endmacro %}

{% macro email_local_part(expr) -%}
    split_part({{ expr }}, '@', 1)
{%- endmacro %}

{% macro email_domain(expr) -%}
    split_part({{ expr }}, '@', 2)
{%- endmacro %}

{% macro is_role_mailbox(email_expr) -%}
    ({{ email_local_part(email_expr) }} in ('{{ var("role_mailboxes") | join("', '") }}'))
{%- endmacro %}

{% macro is_free_email_domain(domain_expr) -%}
    ({{ domain_expr }} in ('{{ var("free_email_domains") | join("', '") }}'))
{%- endmacro %}

{% macro normalize_phone(expr) -%}
    nullif(regexp_replace({{ expr }}, '[^0-9]', '', 'g'), '')
{%- endmacro %}
