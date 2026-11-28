import io
import os
from pathlib import Path
import matplotlib.pyplot as plt
import networkx as nx
import RWjson
import time

from docx import Document
from docx.shared import Cm, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


from itertools import product


# -----------------------------------------------------------------------------
# Parameters
# -----------------------------------------------------------------------------

M_MAX = 6       # maximum depth
N_MAX = 8       # maximum width


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


def main():

    doc = Document()

    h = get_input("inputs")

    image_stream = draw_figure_2(h)

    # p = doc.add_paragraph("Internal links: blue")

    doc.add_picture(image_stream)

    print(
            "nodes:", h.number_of_nodes(),
            "edges:", h.number_of_edges(),
            "depth:", graph_depth(h),
            "width:", graph_width(h),
    )
    time0 = time.time()

    subtrees = generate_all_subtrees_optimized(h)

    print("Number of subtrees:", len(subtrees))

    assert all(graph_depth(g) <= M_MAX for g in subtrees)
    assert all(graph_width(g) <= N_MAX for g in subtrees)

    for i, g in enumerate(subtrees):
        root = next(v for v in g if g.in_degree(v) == 0)

        print(
            f"{i}: "
            f"nodes={g.number_of_nodes()}, "
            f"edges={g.number_of_edges()}, "
            f"root={root}"
        )

        image_stream = draw_figure_2(g)
        doc.add_picture(image_stream)

    # pth = os.path.join(self.model_dir, "LNode.docx")
    doc.save("generate_all_subtrees.docx")    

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

        # if is_radial_tree(g):
        #     candidates.append(g)

        if is_radial_tree(g):

            m = graph_depth(g)
            n = graph_width(g)

            if m <= M_MAX and n <= N_MAX:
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


def generate_all_subtrees_optimized(h):

    """
    Generates all connected subtrees of a rooted directed tree.

    Constraints:
        depth <= M_MAX
        width <= N_MAX
    """

    # -----------------------------------------------------------------
    # Validate input graph
    # -----------------------------------------------------------------

    if not nx.is_directed_acyclic_graph(h):
        raise ValueError("Input graph must be a DAG.")

    if not nx.is_weakly_connected(h):
        raise ValueError("Input graph must be connected.")

    if any(h.in_degree(v) > 1 for v in h):
        raise ValueError(
            "Input graph is not a directed tree."
        )

    if h.number_of_edges() == 0:
        return []

    # -----------------------------------------------------------------
    # Generate all possible edge configurations rooted at node.
    # -----------------------------------------------------------------

    def generate_configurations(node, remaining_depth):

        # Empty configuration is always possible.
        yield frozenset()

        if remaining_depth == 0:
            return

        children = list(h.successors(node))

        if not children:
            return

        child_options = []

        for child in children:

            options = [frozenset()]

            for sub_edges in generate_configurations(
                child,
                remaining_depth - 1
            ):

                options.append(
                    frozenset([(node, child)]) | sub_edges
                )

            child_options.append(options)

        # Combine choices from all children.
        for combination in product(*child_options):

            edges = frozenset().union(
                *(e for e in combination if e is not None)
            )

            yield edges

    # -----------------------------------------------------------------
    # Generate subtrees rooted at every node.
    # -----------------------------------------------------------------

    candidates = []
    seen = set()

    for root in h.nodes:

        for edge_set in generate_configurations(
            root,
            M_MAX
        ):

            if not edge_set:
                continue

            g = h.edge_subgraph(edge_set).copy()

            # Check maximum width.
            if graph_width(g) <= N_MAX and edge_set not in seen:

                candidates.append(g)
                seen.add(edge_set)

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
    fig = plt.figure()
    nx.draw(G,
        pos,
        with_labels=True,
        font_size=10,
        node_size=500,
        node_color="lightblue",
        arrows=True)
    plt.axis("equal")
    # # # plt.show()
    # # return fig
    # Save figure to memory
    image_stream = io.BytesIO()
    fig.savefig(image_stream, format='png', dpi=300, bbox_inches='tight')
    image_stream.seek(0)
    return image_stream


def draw_figure_2(G):

    pos = nx.nx_agraph.graphviz_layout(G, prog="dot")

    fig = plt.figure()

    nx.draw(
        G,
        pos,
        with_labels=True,
        font_size=10,
        node_size=500,
        node_color="lightblue",
        arrows=True
    )

    plt.axis("equal")

    image_stream = io.BytesIO()

    fig.savefig(
        image_stream,
        format="png",
        dpi=300,
        bbox_inches="tight"
    )

    image_stream.seek(0)

    plt.close(fig)

    return image_stream



# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


if __name__ == "__main__":
    main()


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
