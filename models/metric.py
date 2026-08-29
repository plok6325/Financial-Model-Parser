"""Metric semantics (Level 3)."""
from __future__ import annotations

from pydantic import BaseModel


class MetricSemantic(BaseModel):
    metric_id: str = ""
    name: str
    canonical_name: str | None = None
    metric_type: str = "unknown"
    # financial_statement | operating_driver | assumption | subtotal |
    # calculated_metric | valuation_metric | share_count | tax_metric |
    # margin | growth_rate | unknown
    company: str | None = None
    business_segment: str | None = None
    unit: str | None = None
    source_sheet: str
    source_range: str
    row: int | None = None
    confidence: float = 0.0
    rationale: str | None = None  # explainability: why this interpretation
