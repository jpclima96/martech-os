{#- Connected components by minimum-label propagation, unrolled into a fixed number of rounds.

    `edges` is a relation with columns (node_a, node_b), undirected. Every node starts with its own
    label; each round, a node takes the smallest label among itself and its neighbours. After
    enough rounds every node carries the smallest node id of its component. Each round is kept
    as a CTE (`labels_<n>`), so a test can prove convergence: the last round changes nothing.
    Returns a select of (node, label, label_previous). -#}
{% macro connected_components(edges, iterations) %}
    with undirected_edges as (
        select node_a, node_b from {{ edges }}
        union
        select node_b as node_a, node_a as node_b from {{ edges }}
    ),

    labels_0 as (
        select distinct
            node_a as node,
            node_a as label
        from undirected_edges
    ),

    {% for i in range(1, iterations + 1) %}
        labels_{{ i }} as (
            select
                l.node,
                least(l.label, coalesce(min(n.label), l.label)) as label
            from labels_{{ i - 1 }} as l
            left join undirected_edges as e on l.node = e.node_a
            left join labels_{{ i - 1 }} as n on e.node_b = n.node
            group by l.node, l.label
        ){{ "," if not loop.last }}
    {% endfor %}

    select
        final.node,
        final.label,
        previous.label as label_previous
    from labels_{{ iterations }} as final
    inner join labels_{{ iterations - 1 }} as previous on final.node = previous.node
{% endmacro %}
