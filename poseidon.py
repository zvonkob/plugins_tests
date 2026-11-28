from pathlib import Path
import time

import matplotlib.pyplot as plt
import networkx as nx

import RWjson


def main():

    time0 = time.time()

    h = get_input("inputs")

    candidates = generate_candidates(
            h,
            m_min=2,
            m_max=6,
            n_min=3,
            n_max=8,
            beam_width=100,
            max_states=10000,
    )

    if candidates is None:
        print("There are no candidates")
        return

    print("Number of candidates:", len(candidates))

    time1 = time.time() - time0

    print(f"Time required: {time1:.1f} sec.")

    draw_figure(h)

    for i, g in enumerate(candidates):
        print(
                i+1,
                "nodes:", g.number_of_nodes(),
                "edges:", g.number_of_edges(),
                "depth:", graph_depth(g),
                "width:", graph_width(g)
        )
        draw_figure(g)


def get_input(pth):
    """prebere omrežje"""
    files = []
    for file in Path(pth).iterdir():
        if not file.is_file(): continue
        if file.suffix != ".json": continue
        if not file.stem.endswith("_RW"): continue
        files.append(file)
    i = get_input_input(files)
    # i = 4
    file = files[i-1]
    h = RWjson.RWjson_to_nx(file.parent, file.name[:-8])
    return h


def get_input_input(files):
    for i, file in enumerate(files, start=1):
        print(f"    {i}. {file.stem[:-3]}")
    while True:
        try:
            i = int(input("Izberi številko: "))
            if 1 <= i <= len(files): break
            raise ValueError
        except ValueError: continue
    print(f"    i = {i}")
    return i


# def split_graph(h, m, n):

#     if not nx.is_directed_acyclic_graph(h):
#         raise ValueError("Input graph must be a DAG")

#     if not nx.is_weakly_connected(h):
#         raise ValueError("Input graph must be connected")

#     if m < 1 or n < 1:
#         raise ValueError("m and n must both be >= 1")

#     if h.number_of_edges() == 0:
#         raise ValueError("Input graph must contain at least one edge")

#     # Start with one subgraph per original edge
#     parts = [{(u, v)} for u, v in h.edges()]

#     def make_graph(edges):
#         return h.edge_subgraph(edges).copy()

#     def valid(edges):
#         g = make_graph(edges)

#         return (
#             nx.is_weakly_connected(g)
#             and g.number_of_edges() >= 1
#             and graph_depth(g) <= m
#             and graph_width(g) <= n
#         )

#     # Repeatedly merge compatible subgraphs
#     changed = True

#     while changed:

#         changed = False

#         for i in range(len(parts)):

#             if changed:
#                 break

#             gi = make_graph(parts[i])
#             nodes_i = set(gi.nodes())

#             for j in range(i + 1, len(parts)):

#                 gj = make_graph(parts[j])
#                 nodes_j = set(gj.nodes())

#                 # Only merge subgraphs sharing a node
#                 if not nodes_i.intersection(nodes_j):
#                     continue

#                 combined = parts[i] | parts[j]

#                 if valid(combined):

#                     parts[i] = combined
#                     parts.pop(j)

#                     changed = True
#                     break

#     # Construct final DiGraphs
#     result = [make_graph(edges) for edges in parts]

#     # Final validation
#     for g in result:

#         assert nx.is_weakly_connected(g)
#         assert g.number_of_edges() >= 1
#         assert graph_depth(g) <= m
#         assert graph_width(g) <= n

#     return result


def generate_candidates(
    h,
    m_min,
    m_max,
    n_min,
    n_max,
    beam_width=100,
    max_states=10000,
):
    """
    Generate valid overlapping subgraphs.

    Every original edge must be covered by at least one candidate.
    """

    if not nx.is_directed_acyclic_graph(h):
        raise ValueError("Input graph must be a DAG.")

    if not nx.is_weakly_connected(h):
        raise ValueError("Input graph must be weakly connected.")

    if m_min < 1 or m_max < m_min:
        raise ValueError("Invalid depth limits.")

    if n_min < 1 or n_max < n_min:
        raise ValueError("Invalid width limits.")

    candidates = []
    covered_edges = set()

    for edge in h.edges:

        if edge in covered_edges:
            continue

        g = generate_candidate_for_edge(
            h,
            edge,
            m_min,
            m_max,
            n_min,
            n_max,
            beam_width=beam_width,
            max_states=max_states,
        )

        if g is None:
            raise RuntimeError(
                f"Search failed to find a valid candidate "
                f"containing edge {edge}."
            )

        candidates.append(g)
        covered_edges.update(g.edges())

    # Mandatory coverage verification.
    missing_edges = set(h.edges()) - covered_edges

    if missing_edges:
        raise RuntimeError(
            f"Candidate coverage failure: {missing_edges}"
        )

    return candidates


def verify_candidate_coverage(h, candidates):

    covered_edges = set()

    for g in candidates:
        covered_edges.update(g.edges())

    original_edges = set(h.edges())

    missing = original_edges - covered_edges

    if missing:
        raise ValueError(
            f"{len(missing)} original edges are not covered "
            f"by any candidate: {missing}"
        )

    return True


def candidate_score(g, m_min, n_min, n_max):
    """
    Lower score means a more promising candidate.
    """
    d = graph_depth(g)
    w = graph_width(g)

    depth_deficit = max(0, m_min - d)
    width_deficit = max(0, n_min - w)
    width_excess = max(0, w - n_max)

    return depth_deficit + width_deficit + width_excess


def generate_candidate_for_edge(
    h,
    seed_edge,
    m_min,
    m_max,
    n_min,
    n_max,
    beam_width=100,
    max_states=10000,
):
    """
    Search for one valid candidate containing seed_edge.

    Returns:
        A valid DiGraph, or None if the search fails.
    """

    seed = frozenset([seed_edge])

    beam = [seed]
    visited = {seed}
    states_examined = 0

    while beam and states_examined < max_states:

        next_beam = []

        for edge_set in beam:

            states_examined += 1

            g = h.edge_subgraph(edge_set).copy()

            d = graph_depth(g)
            w = graph_width(g)

            # Depth cannot decrease when edges are added.
            if d > m_max:
                continue

            # Check whether this is a valid candidate.
            if (
                m_min <= d <= m_max
                and n_min <= w <= n_max
                and g.number_of_edges() > 0
                and nx.is_weakly_connected(g)
            ):
                return g

            # Find all edges that can extend the current graph.
            boundary_edges = set()

            for node in g.nodes:
                boundary_edges.update(h.edges(node))
                boundary_edges.update(h.in_edges(node))

            boundary_edges.difference_update(edge_set)

            for e in boundary_edges:

                new_edge_set = edge_set | frozenset([e])

                if new_edge_set in visited:
                    continue

                visited.add(new_edge_set)

                new_g = h.edge_subgraph(new_edge_set).copy()

                # Depth is monotonic, so this is a safe pruning rule.
                if graph_depth(new_g) > m_max:
                    continue

                next_beam.append(new_edge_set)

        # Keep the most promising states.
        next_beam.sort(
            key=lambda s: candidate_score(
                h.edge_subgraph(s),
                m_min,
                n_min,
                n_max,
            )
        )

        beam = next_beam[:beam_width]

    return None


def graph_levels(h):
    """Return nodes grouped by their levels."""

    return list(nx.topological_generations(h))


def graph_depth(g):
    if g.number_of_edges() == 0:
        return 0
    return nx.dag_longest_path_length(g)



def graph_width(g):
    return sum(
        1 for v in g
        if g.out_degree(v) == 0
    )


def draw_figure(G):
    pos = nx.nx_agraph.graphviz_layout(G, prog="dot")
    plt.figure()
    nx.draw(G,
        pos,
        with_labels=True,
        font_size=10,
        node_size=500,
        node_color="lightblue",
        arrows=True)
    plt.axis("equal")
    plt.show()


if __name__ == "__main__":
    main()










