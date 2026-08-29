"""LLM schemas: every semantic task returns structured output only.

Free-form text is never accepted as internal system data (doc section 15).
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class SheetClassification(BaseModel):
    sheet: str
    semantic_type: str = "unknown"
    description: str | None = None
    confidence: float = 0.0


class RegionClassification(BaseModel):
    region_id: str
    region_type: str = "unknown"
    title: str | None = None
    entity: str | None = None
    confidence: float = 0.0


class MetricExtraction(BaseModel):
    rows: list[MetricRow] = Field(default_factory=list)


class MetricRow(BaseModel):
    row: int
    label: str
    name: str
    canonical_name: str | None = None
    metric_type: str = "unknown"
    business_segment: str | None = None
    unit: str | None = None
    is_metric: bool = True
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    rationale: str | None = None


class FormulaInterpretation(BaseModel):
    target_row: int
    relationship_type: str = "driver_formula"  # driver_formula | aggregation | other
    semantic_formula: str | None = None
    drivers: list[int] = Field(default_factory=list)  # input row numbers
    operator: str | None = None  # multiply | add | subtract | divide | sum | other
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ReconciliationDecision(BaseModel):
    group_id: str
    member_metric_ids: list[str]
    canonical_name: str
    canonical_metric_id: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ModelSummary(BaseModel):
    summary: str
    revenue_path: str | None = None
    eps_path: str | None = None
    key_drivers: list[str] = Field(default_factory=list)
    key_assumptions: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
