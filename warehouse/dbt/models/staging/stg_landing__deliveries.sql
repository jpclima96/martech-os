{#- The deliveries the landing zone holds: the decision-time export and, once the world has
    responded to the stack's decisions, the later delivery with what happened after them. -#}
select
    manifest_file,
    phase,
    files,
    records
from {{ source('raw', '_landing_manifests') }}
