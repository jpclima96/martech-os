-- The identity graph must reach a fixed point within `identity_max_iterations` rounds: if the
-- last round still moved a label, components are not final and the iterations must be raised.
select
    node,
    label,
    label_previous
from {{ ref('int_identity__components') }}
where label != label_previous
