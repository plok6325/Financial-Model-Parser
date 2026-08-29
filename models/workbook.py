"""Structural layer models: facts extracted deterministically from the xlsx.

Nothing in this module is ever produced by an LLM. These are the
Structural Truth types defined in section 2.1 of the design doc.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class CellFact(BaseModel):
    """A single cell: coordinate, value, formula, style, merge info."""

    sheet: str
    row: int
    col: int
    a1: str
    raw_value: Any = None
    display_value: str | None = None
    formula: str | None = None  # raw formula without leading '='
    number_format: str | None = None
    bold: bool = False
    italic: bool = False
    font_color: str | None = None
    fill_color: str | None = None
    is_merged_master: bool = False
    is_merged_slave: bool = False
    hidden: bool = False


class DependencyEdgeFact(BaseModel):
    """Structural formula dependency: `source` cell's formula references `target`."""

    source_sheet: str
    source_a1: str
    target_sheet: str
    target_a1: str | None = None
    target_range: str | None = None
    target_ref: str  # original reference string from the formula
    edge_type: str = "cell_to_cell"


class NamedRangeFact(BaseModel):
    name: str
    sheet: str | None = None
    ref: str


class SheetFact(BaseModel):
    name: str
    index: int
    used_range: str | None = None
    hidden_rows: list[int] = Field(default_factory=list)
    hidden_cols: list[int] = Field(default_factory=list)
    merged_regions: list[str] = Field(default_factory=list)
    cells: dict[str, CellFact] = Field(default_factory=dict)  # keyed by A1


class StructuralWorkbook(BaseModel):
    """Level-0 output of the Excel Parser adapter."""

    path: str
    sheets: list[SheetFact] = Field(default_factory=list)
    dependency_edges: list[DependencyEdgeFact] = Field(default_factory=list)
    named_ranges: list[NamedRangeFact] = Field(default_factory=list)
    external_links: list[str] = Field(default_factory=list)
    total_cells: int = 0
    total_formulas: int = 0
    parse_duration_ms: float = 0.0

    def sheet(self, name: str) -> SheetFact | None:
        return next((s for s in self.sheets if s.name == name), None)
