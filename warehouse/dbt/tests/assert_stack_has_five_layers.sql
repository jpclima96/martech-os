-- The stack must have exactly the five layers 1..5 from the article (layer 0 is the simulator).
-- Returns a row (= test failure) when that is not the case.
with stack as (
    select layer_number
    from {{ ref('stack_layers') }}
    where layer_number between 1 and 5
)

select
    count(*) as layer_count,
    count(distinct layer_number) as distinct_layers
from stack
having count(*) != 5 or count(distinct layer_number) != 5
