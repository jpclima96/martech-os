{#- Connected components of the identity graph (minimum-label propagation, see the macro). The
    test `assert_identity_graph_converged` fails if the last round still changed a label. -#}
{{ connected_components(ref('int_identity__edges'), var('identity_max_iterations') | int(8)) }}
