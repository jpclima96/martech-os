{#- Marketing channel from (canonical) source / medium — a simplified GA4 default channel
    grouping. Keys match the business's own channel list. -#}
{% macro channel_from_source_medium(source, medium) -%}
    case
        when {{ source }} = 'meta' then 'meta'
        when {{ source }} = 'linkedin' then 'linkedin'
        when {{ source }} = 'google' and {{ medium }} = 'cpc' then 'google_ads'
        when {{ medium }} = 'organic' then 'organic_search'
        when {{ medium }} = 'referral' then 'referral'
        when {{ source }} = '(direct)' or {{ medium }} = '(none)' then 'direct'
    end
{%- endmacro %}

{% macro channel_group(channel) -%}
    case {{ channel }}
        when 'meta' then 'Paid Social'
        when 'linkedin' then 'Paid Social'
        when 'google_ads' then 'Paid Search'
        when 'organic_search' then 'Organic Search'
        when 'referral' then 'Referral'
        when 'direct' then 'Direct'
        else 'Unassigned'
    end
{%- endmacro %}

{% macro platform_channel(platform) -%}
    case {{ platform }}
        when 'meta' then 'meta'
        when 'google' then 'google_ads'
        when 'linkedin' then 'linkedin'
    end
{%- endmacro %}

{#- Canonical UTM value from the controlled vocabulary (seed generated from
    tracking/utm_vocabulary.yaml). Null when the value is missing or not in the vocabulary. -#}
{% macro canonical_utm(utm_field, expr) -%}
    (
        select v.canonical_value
        from {{ ref('utm_vocabulary') }} as v
        where v.utm_field = '{{ utm_field }}' and v.lookup_value = lower(trim({{ expr }}))
    )
{%- endmacro %}

{#- canonical | mapped (known variant) | unknown (needs a human decision) | missing -#}
{% macro utm_status(raw_expr, canonical_expr) -%}
    case
        when nullif(trim({{ raw_expr }}), '') is null then 'missing'
        when {{ raw_expr }} = {{ canonical_expr }} then 'canonical'
        when {{ canonical_expr }} is not null then 'mapped'
        else 'unknown'
    end
{%- endmacro %}

{% macro local_date(ts) -%}
    cast(timezone('{{ var("business_timezone") }}', {{ ts }}) as date)
{%- endmacro %}
