{#- Use the folder's schema name as-is (staging, intermediate, marts, seeds) instead of dbt's
    default "<target schema>_<custom schema>", so queries read `marts.dim_contacts`. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}
