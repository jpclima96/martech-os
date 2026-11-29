{#- Every record and identifier → one person_id. The id is a hash of the component's smallest
    node, so it is stable as long as that node exists. -#}
select
    node,
    split_part(node, ':', 1) as node_type,
    substr(node, length(split_part(node, ':', 1)) + 2) as node_value,
    'P' || substr(md5(label), 1, 15) as person_id
from {{ ref('int_identity__components') }}
