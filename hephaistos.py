import io
from pathlib import Path
import matplotlib.pyplot as plt
import networkx as nx
import RWjson
import time

from docx import Document
from docx.shared import Cm, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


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
    doc.add_picture(image_stream)

    print(
            "nodes:", h.number_of_nodes(),
            "edges:", h.number_of_edges(),
            "depth:", graph_depth(h),
            "width:", graph_width(h),
)
    time0 = time.time()

    candidates = generate_candidates(
            h,
            m_min=2,
            m_max=M_MAX,
            n_min=3,
            n_max=N_MAX,
            beam_width=100,
            max_states=10000,
    )

    if candidates is None:
        print("There are no candidates")
        return

    time1 = time.time() - time0

    print(f"Time required: {time1:.1f} sec.")

    print("Number of candidates:", len(candidates))

    for i, g in enumerate(candidates):
    #     print(
    #             i+1,
    #             "nodes:", g.number_of_nodes(),
    #             "edges:", g.number_of_edges(),
    #             "depth:", graph_depth(g),
    #             "width:", graph_width(g)
    #     )
        image_stream = draw_figure_2(g)
        doc.add_picture(image_stream)
        
        # draw_figure(g)
    doc.save("hephaistos.docx")    

    draw_figure(h)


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

    m_max and n_max are fixed. If candidate generation fails,
    m_min and/or n_min are reduced automatically. The first
    successful pair of minimum limits is used.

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

    if h.number_of_edges() == 0:
        raise ValueError("Input graph must contain edges.")

    # Try the smallest total reduction first. If equally costly,
    # prefer reducing n_min before reducing m_min.
    attempts = []
    for depth_reduction in range(m_min):
        for width_reduction in range(n_min):
            trial_m_min = m_min - depth_reduction
            trial_n_min = n_min - width_reduction
            attempts.append((
                depth_reduction + width_reduction,
                width_reduction,
                depth_reduction,
                trial_m_min,
                trial_n_min,
            ))

    attempts.sort()
    failures = []

    ii = 0

    for _, _, _, trial_m_min, trial_n_min in attempts:
        try:
            candidates = _generate_candidates_once(
                ii,
                h,
                trial_m_min,
                m_max,
                trial_n_min,
                n_max,
                beam_width=beam_width,
                max_states=max_states,
            )
        except RuntimeError as exc:
            failures.append((trial_m_min, trial_n_min, str(exc)))
            continue

        if (trial_m_min, trial_n_min) != (m_min, n_min):
            import warnings
            warnings.warn(
                "Candidate generation required relaxed minimum limits: "
                f"m_min={trial_m_min}, n_min={trial_n_min}. "
                f"The maximum limits remain m_max={m_max}, n_max={n_max}.",
                RuntimeWarning,
            )

        return candidates

    last_error = failures[-1][2] if failures else "No attempt was made."
    raise RuntimeError(
        "Candidate generation failed for all permitted minimum limits. "
        f"The fixed maximum limits were m_max={m_max}, n_max={n_max}. "
        f"Last error: {last_error}"
    )


def _generate_candidates_once(
    ii, 
    h,
    m_min,
    m_max,
    n_min,
    n_max,
    beam_width=100,
    max_states=10000,
):
    """Generate candidates using one fixed pair of minimum limits."""

    candidates = []
    covered_edges = set()

    for edge in h.edges():
        if edge in covered_edges:
            continue

        g = generate_candidate_for_edge(
            h,
            edge,
            m_min,
            m_max,
            n_min,
            n_max,
            covered_edges=covered_edges,
            beam_width=beam_width,
            max_states=max_states,
        )

        if g is None:
            raise RuntimeError(
                f"Search failed to find a valid candidate "
                f"containing edge {edge} with "
                f"m_min={m_min}, m_max={m_max}, "
                f"n_min={n_min}, n_max={n_max}."
            )

        ii += 1
        print(
                "figure:", ii,
                "nodes:", g.number_of_nodes(),
                "edges:", g.number_of_edges(),
                "depth:", graph_depth(g),
                "width:", graph_width(g)
        )

        candidates.append(g)
        covered_edges.update(g.edges())

    missing_edges = set(h.edges()) - covered_edges
    if missing_edges:
        raise RuntimeError(
            f"Candidate coverage failure: {missing_edges}"
        )

    return candidates


# -----------------------------------------------------------------------------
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


def generate_candidate_for_edge(
    h,
    seed_edge,
    m_min,
    m_max,
    n_min,
    n_max,
    covered_edges=None,
    beam_width=100,
    max_states=10000,
):
    """
    Search for the best valid candidate containing seed_edge.

    Returns:
        Best valid DiGraph found, or None.
    """

    if covered_edges is None:
        covered_edges = set()

    seed = frozenset([seed_edge])

    beam = [seed]
    visited = {seed}

    best_candidate = None
    best_quality = None

    states_examined = 0
    all_edges = list(h.edges())

    while beam and states_examined < max_states:

        next_beam = []

        for edge_set in beam:

            if states_examined >= max_states:
                break

            states_examined += 1

            g = h.edge_subgraph(edge_set).copy()

            d = graph_depth(g)
            w = graph_width(g)

            # Depth cannot decrease when edges are added.
            if d > m_max:
                continue

            # Check whether this candidate is valid.
            if (
                m_min <= d <= m_max
                and n_min <= w <= n_max
                and g.number_of_edges() > 0
                and nx.is_weakly_connected(g)
            ):

                quality = candidate_quality(
                    g,
                    covered_edges,
                    h.number_of_nodes(),
                    h.number_of_edges(),
                )

                if (
                    best_quality is None
                    or quality > best_quality
                ):
                    best_candidate = g
                    best_quality = quality

            # Find all edges adjacent to the current candidate.
            candidate_nodes = set(g.nodes())

            boundary_edges = [
                e for e in all_edges
                if e not in edge_set
                and (
                    e[0] in candidate_nodes
                    or e[1] in candidate_nodes
                )
            ]

            for e in boundary_edges:

                new_edge_set = edge_set | frozenset([e])

                if new_edge_set in visited:
                    continue

                visited.add(new_edge_set)

                new_g = h.edge_subgraph(new_edge_set).copy()

                # Adding edges cannot reduce DAG depth.
                if graph_depth(new_g) > m_max:
                    continue

                next_beam.append(new_edge_set)

        # Keep the most promising partial candidates.
        next_beam.sort(
            key=lambda s: partial_score(
                h.edge_subgraph(s),
                m_min,
                m_max,
                n_min,
                n_max,
                covered_edges,
            )
        )

        beam = next_beam[:beam_width]

    return best_candidate


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------


def partial_score(
    g,
    m_min,
    m_max,
    n_min,
    n_max,
    covered_edges,
):
    """
    Lower score means a more promising partial candidate.
    """

    d = graph_depth(g)
    w = graph_width(g)

    depth_deficit = max(0, m_min - d)
    width_deficit = max(0, n_min - w)
    width_excess = max(0, w - n_max)

    new_edges = len(set(g.edges()) - covered_edges)
    overlap = len(set(g.edges()) & covered_edges)

    return (
        depth_deficit + width_deficit + width_excess,
        -new_edges,
        overlap,
        -(g.number_of_nodes() + g.number_of_edges()),
    )


# -----------------------------------------------------------------------------


def candidate_quality(g, covered_edges, total_nodes, total_edges):
    """
    Higher values are better.

    Priority:
      1. More newly covered edges.
      2. Less overlap with previously covered edges.
      3. Larger balanced size (nodes and edges).
    """

    edges = set(g.edges())

    new_edges = len(edges - covered_edges)
    overlap = len(edges & covered_edges)

    node_ratio = g.number_of_nodes() / total_nodes
    edge_ratio = g.number_of_edges() / total_edges

    balanced_size = min(node_ratio, edge_ratio)
    total_size = g.number_of_nodes() + g.number_of_edges()

    return (
        new_edges,
        -overlap,
        balanced_size,
        total_size,
    )


# -----------------------------------------------------------------------------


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


if __name__ == "__main__":
    main()

# -----------------------------------------------------------------------------

