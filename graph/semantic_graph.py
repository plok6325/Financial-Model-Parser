"""P6: Semantic Graph — Company/Segment/Metric/Period nodes, typed edges."""
from __future__ import annotations

import networkx as nx

from models.financial_model_ir import FinancialModelIR

NODE_TYPE = "node_type"


class SemanticGraph:
    def __init__(self, ir: FinancialModelIR) -> None:
        self.ir = ir
        self.g = nx.MultiDiGraph()

        company = ir.company.name if ir.company else "Unknown"
        self.g.add_node(company, **{NODE_TYPE: "company"})

        for seg in ir.segments:
            self.g.add_node(seg.name, **{NODE_TYPE: "segment"})
            self.g.add_edge(seg.name, company, key="belongs_to", relationship="belongs_to")

        for m in ir.metrics:
            self.g.add_node(m.metric_id, **{NODE_TYPE: "metric"}, name=m.name, metric_type=m.metric_type, unit=m.unit)
            if m.business_segment:
                if m.business_segment not in self.g:
                    self.g.add_node(m.business_segment, **{NODE_TYPE: "segment"})
                    self.g.add_edge(m.business_segment, company, key="belongs_to", relationship="belongs_to")
                self.g.add_edge(m.metric_id, m.business_segment, key="belongs_to", relationship="belongs_to")

        for r in ir.relationships:
            self.g.add_edge(
                r.source_metric,
                r.target_metric,
                key=r.relationship,
                relationship=r.relationship,
                operator=r.operator,
                semantic_formula=r.semantic_formula,
                structural_source=r.structural_source,
                semantic_source=r.semantic_source,
            )

    # -- helpers ---------------------------------------------------------
    def metrics(self) -> list[str]:
        return [n for n, d in self.g.nodes(data=True) if d.get(NODE_TYPE) == "metric"]

    def search(self, query: str, limit: int = 10) -> list[str]:
        q = query.lower()
        scored = []
        for mid in self.metrics():
            name = (self.g.nodes[mid].get("name") or "").lower()
            score = 0.0
            if q == name:
                score = 1.0
            elif q in name:
                score = 0.8
            else:
                tokens = [t for t in q.split() if len(t) > 2]
                hit = sum(1 for t in tokens if t in name)
                score = 0.6 * hit / max(len(tokens), 1)
            if score > 0:
                scored.append((score, mid))
        scored.sort(reverse=True)
        return [mid for _, mid in scored[:limit]]

    def upstream(self, metric_id: str, depth: int = 3) -> dict:
        return self._walk(metric_id, depth, reverse=True)

    def downstream(self, metric_id: str, depth: int = 3) -> dict:
        return self._walk(metric_id, depth, reverse=False)

    def _walk(self, metric_id: str, depth: int, reverse: bool) -> dict:
        tree: dict = {"metric": metric_id, "via": []}
        frontier = {metric_id: tree}
        seen = {metric_id}
        for _ in range(depth):
            nxt: dict[str, dict] = {}
            for node, sub in frontier.items():
                edges = self.g.in_edges(node, data=True) if reverse else self.g.out_edges(node, data=True)
                for u, v, d in edges:
                    other = u if reverse else v
                    if other not in self.g or self.g.nodes[other].get(NODE_TYPE) != "metric":
                        continue
                    if other in seen:
                        continue
                    seen.add(other)
                    child = {"metric": other, "via": [{"edge": d.get("relationship"), "operator": d.get("operator"), "formula": d.get("semantic_formula")}]}
                    sub.setdefault("via", [])
                    sub.setdefault("drivers" if reverse else "impacts", []).append(child)
                    nxt[other] = child
            frontier = nxt
            if not frontier:
                break
        return tree

    def path(self, source: str, target: str) -> list[str] | None:
        try:
            return nx.shortest_path(self.g, source, target)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def to_json(self) -> dict:
        try:
            return nx.node_link_data(self.g, edges="links")
        except TypeError:  # networkx < 3.4 keyword
            return nx.node_link_data(self.g)
