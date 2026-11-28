from pathlib import Path
import matplotlib.pyplot as plt
import networkx as nx
import RWjson
import time


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


def main():

    h = get_input("inputs")

    print(
            "nodes:", h.number_of_nodes(),
            "edges:", h.number_of_edges(),
            "depth:", graph_depth(h),
            "width:", graph_width(h),
    )
    time0 = time.time()

    subtrees = generate_all_subtrees(h)

    print("Number of subtrees:", len(subtrees))

    for i, g in enumerate(subtrees):
        root = next(v for v in g if g.in_degree(v) == 0)

        print(
            f"{i}: "
            f"nodes={g.number_of_nodes()}, "
            f"edges={g.number_of_edges()}, "
            f"root={root}"
        )

        draw_figure(g)

    time1 = time.time() - time0

    print(f"Time required: {time1:.1f} sec.")


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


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


# -----------------------------------------------------------------------------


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


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


def generate_all_subtrees(h):
    """
    Generates all connected subtrees of a rooted directed tree.

    Every subtree:
      - is a DiGraph,
      - has at least one edge,
      - is weakly connected,
      - is acyclic,
      - has exactly one root,
      - has at most one predecessor per node.
    """

    if not nx.is_directed_acyclic_graph(h):
        raise ValueError("Input graph must be a DAG.")

    if not nx.is_weakly_connected(h):
        raise ValueError("Input graph must be connected.")

    if any(h.in_degree(v) > 1 for v in h):
        raise ValueError(
            "Input graph is not a directed tree: "
            "some nodes have more than one predecessor."
        )

    if h.number_of_edges() == 0:
        return []

    # Each edge is a starting point.
    stack = [
        frozenset([e])
        for e in h.edges()
    ]

    candidates = []
    seen = set()

    while stack:

        edge_set = stack.pop()

        if edge_set in seen:
            continue

        seen.add(edge_set)

        g = h.edge_subgraph(edge_set).copy()

        if is_radial_tree(g):
            candidates.append(g)

        # Expand by adding edges adjacent to the current subtree.
        boundary = set()

        for u, v in edge_set:
            boundary.update(h.out_edges(v))
            boundary.update(h.in_edges(u))

            boundary.update(h.out_edges(u))
            boundary.update(h.in_edges(v))

        boundary.difference_update(edge_set)

        for e in boundary:

            new_edge_set = edge_set | frozenset([e])

            if new_edge_set not in seen:
                stack.append(new_edge_set)

    return candidates


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


def is_radial_tree(g):
    """
    Checks whether g is a connected directed tree
    with exactly one root.
    """

    if g.number_of_edges() == 0:
        return False

    if not nx.is_directed_acyclic_graph(g):
        return False

    if not nx.is_weakly_connected(g):
        return False

    # Every node has at most one predecessor.
    if any(g.in_degree(v) > 1 for v in g):
        return False

    roots = [
        v for v in g
        if g.in_degree(v) == 0
    ]

    return len(roots) == 1


def graph_levels(h):
    """Return nodes grouped by their levels."""

    return list(nx.topological_generations(h))


# -----------------------------------------------------------------------------


def graph_depth(g):
    if g.number_of_edges() == 0:
        return 0
    return nx.dag_longest_path_length(g)


# -----------------------------------------------------------------------------


def graph_width(g):
    return sum(
        1 for v in g
        if g.out_degree(v) == 0
    )


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------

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


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


if __name__ == "__main__":
    main()


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
