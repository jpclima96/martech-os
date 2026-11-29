{#- GA4 export rows, one per event, with the parameters we use pulled out of event_params.

    Incremental by event_date with a lookback window: every run deletes and re-inserts the last
    `ga4_lookback_days` days before the latest event_date already loaded. A row that lands in a
    later daily export (late arrival) still belongs to its own event_date, so the window catches it.
    Without the window it would be skipped for good. -#}
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='event_date',
        on_schema_change='fail'
    )
}}

with source as (
    select *
    from {{ source('raw', 'ga4_events') }}
    where _export_date <= cast('{{ var("ga4_export_until") }}' as date)
),

renamed as (
    select
        strptime(event_date, '%Y%m%d')::date as event_date,
        to_timestamp(event_timestamp / 1000000) as event_at,
        event_timestamp as event_timestamp_us,
        event_name,
        user_pseudo_id as client_id,
        privacy_info.analytics_storage = 'Yes' as has_analytics_consent,
        {{ ga4_param('ga_session_id', 'int') }} as ga_session_id,
        {{ ga4_param('ga_session_number', 'int') }} as ga_session_number,
        {{ ga4_param('page_location') }} as page_location,
        {{ ga4_param('page_title') }} as page_title,
        {{ ga4_param('page_referrer') }} as page_referrer,
        {{ ga4_param('engagement_time_msec', 'int') }} as engagement_time_msec,
        {{ ga4_param('form_id') }} as form_id,
        device.category as device_category,
        device.operating_system,
        device.web_info.browser,
        geo.country as geo_country,
        geo.region as geo_region,
        geo.city as geo_city,
        traffic_source.source as first_touch_source_raw,
        traffic_source.medium as first_touch_medium_raw,
        traffic_source.name as first_touch_campaign,
        collected_traffic_source.manual_source as utm_source_raw,
        collected_traffic_source.manual_medium as utm_medium_raw,
        collected_traffic_source.manual_campaign_name as utm_campaign,
        collected_traffic_source.manual_content as utm_content,
        _export_date as export_date,
        _source_file as source_file
    from source
)

select
    md5(concat_ws(
        '|', coalesce(client_id, '-'), event_timestamp_us, event_name, ga_session_id, page_location
    )) as event_key,
    *,
    export_date > event_date as is_late_arrival
from renamed
{% if is_incremental() %}
    where
        renamed.event_date
        >= (select max(loaded.event_date) from {{ this }} as loaded)
        - {{ var('ga4_lookback_days') }}
{% endif %}
