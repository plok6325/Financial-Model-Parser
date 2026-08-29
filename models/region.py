"""Region models (Level 2)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Region(BaseModel):
    region_id: str
    sheet: str
    range: str  # e.g. "DN380:DV405"
    min_row: int
    max_row: int
    min_col: int
    max_col: int
    region_type: str = "unknown"  # financial_statement | operating_model | driver | assumption | valuation | notes | unknown
    title: str | None = None
    entity: str | None = None  # business segment / entity, e.g. "CCG"
    header_row: int | None = None
    confidence: float = 0.0
    evidence: list[str] = Field(default_factory=list)
