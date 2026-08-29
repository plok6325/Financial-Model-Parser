"""Cell-level formula dependency graph (Structural Truth, P0).

Built strictly from DependencyEdgeFacts produced by the Excel Parser adapter.
The LLM never touches this layer.
"""
from __future__ import annotations

import networkx as nx

from models.workbook import StructuralWorkbook


class StructuralGraph:
    def __init__(self, wb: StructuralWorkbook) -> None:
        self.wb = wb
        self.g = nx.DiGraph()
        for sheet in wb.sheets:
            for a1, cell in sheet.cells.items():
                node = f"{sheet.name}!{a1}"
                self.g.add_node(
                    node,
                    sheet=sheet.name,
                    a1=a1,
                    value=cell.raw_value,
                    formula=cell.formula,
                    bold=cell.bold,
                    number_format=cell.number_format,
                )
        for e in wb.dependency_edges:
            src = f"{e.source_sheet}!{e.source_a1}"
            if e.target_a1:
                tgt = f"{e.target_sheet}!{e.target_a1}"
                if tgt not in self.g:
                    self.g.add_node(tgt, sheet=e.target_sheet, a1=e.target_a1, value=None, formula=None, bold=False, number_format=None)
                self.g.add_edge(tgt, src, kind=e.edge_type, ref=e.target_ref)
            elif e.target_range:
                self._expand_range(src, e)

    def _expand_range(self, src: str, e) -> None:
        """Add one edge per cell inside a referenced range (e.g. SUM(B2:B10))."""
        import re

        m = re.match(r"([A-Z]+)(\d+):([A-Z]+)(\d+)$", e.target_range or "", re.IGNORECASE)
        if not m:
            return
        from openpyxl.utils import column_index_from_string, get_column_letter

        c1, r1, c2, r2 = (
            column_index_from_string(m.group(1).upper()), int(m.group(2)),
            column_index_from_string(m.group(3).upper()), int(m.group(4)),
        )
        n = 0
        for row in range(r1, r2 + 1):
            for col in range(c1, c2 + 1):
                n += 1
                if n > 5000:  # guard against pathological ranges
                    return
                tgt = f"{e.target_sheet}!{get_column_letter(col)}{row}"
                if tgt not in self.g:
                    self.g.add_node(tgt, sheet=e.target_sheet, a1=tgt.split("!")[1], value=None, formula=None, bold=False, number_format=None)
                self.g.add_edge(tgt, src, kind="cell_to_range", ref=e.target_ref)

    # --- queries -------------------------------------------------------
    def predecessors(self, node: str) -> list[str]:
        """Cells that feed into `node` (upstream, structural)."""
        return list(self.g.predecessors(node))

    def successors(self, node: str) -> list[str]:
        """Cells downstream of `node` (its formula consumers)."""
        return list(self.g.successors(node))

    def upstream(self, node: str, depth: int = 3) -> set[str]:
        seen: set[str] = set()
        frontier = [node]
        for _ in range(depth):
            nxt: list[str] = []
            for n in frontier:
                for p in self.g.predecessors(n):
                    if p not in seen:
                        seen.add(p)
                        nxt.append(p)
            frontier = nxt
            if not frontier:
                break
        return seen

    def downstream(self, node: str, depth: int = 3) -> set[str]:
        seen: set[str] = set()
        frontier = [node]
        for _ in range(depth):
            nxt: list[str] = []
            for n in frontier:
                for s in self.g.successors(n):
                    if s not in seen:
                        seen.add(s)
                        nxt.append(s)
            frontier = nxt
            if not frontier:
                break
        return seen

    def formula_of(self, node: str) -> str | None:
        return self.g.nodes[node].get("formula")
