"""P0: Adapter around the `excel-parser` structural engine.

The upstream library (knowledgestack/excel-parser, pinned in pyproject.toml)
performs all deterministic xlsx parsing; this adapter only converts its DTOs
into our Structural Truth models (models/workbook.py). It owns no parsing
logic itself, so the engine can be swapped for an internal fork later.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from excel_parser import parse_workbook
from excel_parser.models.common import CellCoord

from models.workbook import (
    CellFact,
    DependencyEdgeFact,
    NamedRangeFact,
    SheetFact,
    StructuralWorkbook,
)

logger = logging.getLogger(__name__)


def _a1(coord: CellCoord | None) -> str | None:
    if coord is None:
        return None
    try:
        return coord.to_a1()
    except Exception:  # pragma: no cover
        return None


def _cell_fact(cell: Any, sheet_name: str, hidden_cols: set[int], hidden_rows: set[int]) -> CellFact:
    style = cell.style
    font = getattr(style, "font", None) if style else None
    fill = getattr(style, "fill", None) if style else None

    formula = cell.formula
    if formula and not formula.startswith("="):
        formula = "=" + formula

    return CellFact(
        sheet=sheet_name,
        row=cell.coord.row,
        col=cell.coord.col,
        a1=cell.coord.to_a1(),
        raw_value=cell.raw_value if cell.data_type != "f" else None,
        display_value=cell.display_value or (str(cell.formula_value) if cell.formula_value is not None else None),
        formula=formula if cell.data_type == "f" or formula else None,
        number_format=getattr(style, "number_format", None) if style else None,
        bold=bool(font and font.bold),
        italic=bool(font and font.italic),
        font_color=getattr(font, "color", None) if font else None,
        fill_color=getattr(fill, "fg_color", None) if fill else None,
        is_merged_master=bool(cell.is_merged_master),
        is_merged_slave=bool(cell.is_merged_slave),
        hidden=cell.coord.row in hidden_rows or cell.coord.col in hidden_cols,
    )


def load_structural_workbook(path: str | Any) -> StructuralWorkbook:
    """Parse an .xlsx into a StructuralWorkbook using the excel-parser engine."""
    t0 = time.perf_counter()
    # full mode: fast mode skips the formula dependency-graph stage, which is
    # the core Structural Truth this pipeline is built on.
    result = parse_workbook(str(path))
    wbdto = result.workbook

    sheets: list[SheetFact] = []
    total_cells = 0
    total_formulas = 0

    for s in wbdto.sheets:
        hidden_rows = set(s.hidden_rows or set())
        hidden_cols = set(s.hidden_cols or set())
        cells: dict[str, CellFact] = {}
        for key, cell in s.cells.items():
            if cell.is_merged_slave:
                continue  # keep the master's value only
            fact = _cell_fact(cell, s.sheet_name, hidden_cols, hidden_rows)
            cells[fact.a1] = fact
            total_cells += 1
            if fact.formula:
                total_formulas += 1

        sheets.append(
            SheetFact(
                name=s.sheet_name,
                index=s.sheet_index,
                used_range=str(s.used_range) if s.used_range else None,
                hidden_rows=sorted(hidden_rows),
                hidden_cols=sorted(hidden_cols),
                merged_regions=[str(m) for m in (s.merged_regions or [])],
                cells=cells,
            )
        )

    edges: list[DependencyEdgeFact] = []
    dg = getattr(wbdto, "dependency_graph", None)
    for e in (dg.edges if dg else []) or []:
        edges.append(
            DependencyEdgeFact(
                source_sheet=e.source_sheet,
                source_a1=e.source_coord.to_a1(),
                target_sheet=e.target_sheet or e.source_sheet,
                target_a1=_a1(e.target_coord),
                target_range=str(e.target_range) if e.target_range else None,
                target_ref=e.target_ref_string,
                edge_type=str(e.edge_type.value) if hasattr(e.edge_type, "value") else str(e.edge_type),
            )
        )

    named = [
        NamedRangeFact(name=nr.name, sheet=getattr(nr, "sheet_name", None), ref=str(getattr(nr, "ref", "") or ""))
        for nr in (wbdto.named_ranges or [])
    ]

    wb = StructuralWorkbook(
        path=str(path),
        sheets=sorted(sheets, key=lambda s: s.index),
        dependency_edges=edges,
        named_ranges=named,
        external_links=[str(x) for x in (wbdto.external_links or [])],
        total_cells=total_cells,
        total_formulas=total_formulas,
        parse_duration_ms=(time.perf_counter() - t0) * 1000.0,
    )
    logger.info(
        "parsed %s: %d sheets, %d cells, %d formulas, %d dependency edges",
        path, len(wb.sheets), wb.total_cells, wb.total_formulas, len(wb.dependency_edges),
    )
    return wb
