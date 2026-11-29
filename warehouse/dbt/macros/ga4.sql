{#- Value of one GA4 event parameter. BigQuery equivalent:
      (select value.string_value from unnest(event_params) where key = 'page_location')
    DuckDB's list_filter does the same without a correlated subquery (~100x faster here). -#}
{% macro ga4_param(key, value_type='string') -%}
    list_extract(
        list_filter(event_params, lambda p: p.key = '{{ key }}'), 1
    ).value.{{ value_type }}_value
{%- endmacro %}
