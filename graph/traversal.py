"""P7: Traversal helpers over the semantic graph."""
from __future__ import annotations

from graph.semantic_graph import SemanticGraph


def flatten_upstream(sg: SemanticGraph, metric_id: str, depth: int = 3) -> list[str]:
    """All upstream metrics feeding `metric_id`, BFS order."""
    seen: list[str] = []
    frontier = [metric_id]
    for _ in range(depth):
        nxt: list[str] = []
        for n in frontier:
            for u, v, d in sg.g.in_edges(n, data=True):
                if sg.g.nodes[u].get("node_type") == "metric" and u not in seen:
                    seen.append(u)
                    nxt.append(u)
        frontier = nxt
        if not frontier:
            break
    return seen


def flatten_downstream(sg: SemanticGraph, metric_id: str, depth: int = 3) -> list[str]:
    seen: list[str] = []
    frontier = [metric_id]
    for _ in range(depth):
        nxt: list[str] = []
        for n in frontier:
            for u, v, d in sg.g.out_edges(n, data=True):
                if sg.g.nodes[v].get("node_type") == "metric" and v not in seen:
                    seen.append(v)
                    nxt.append(v)
        frontier = nxt
        if not frontier:
            break
    return seen
