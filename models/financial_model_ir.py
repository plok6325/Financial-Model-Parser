"""Financial Model IR (section 12) — the compiled output of the whole pipeline."""
from __future__ import annotations

from pydantic import BaseModel, Field

from models.metric import MetricSemantic
from models.period import Period
from models.relationship import Relationship


class Company(BaseModel):
    name: str
    model_type: str = "unknown"


class Segment(BaseModel):
    segment_id: str
    name: str
    parent: str | None = None


class MetricValue(BaseModel):
    metric_id: str
    period: str  # raw period label
    value: float | None = None
    is_formula: bool = False


class FinancialModelIR(BaseModel):
    workbook_path: str
    company: Company | None = None
    forecast_start: str | None = None
    forecast_end: str | None = None

    segments: list[Segment] = Field(default_factory=list)
    metrics: list[MetricSemantic] = Field(default_factory=list)
    periods: list[Period] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    values: list[MetricValue] = Field(default_factory=list)

    provenance_note: str = (
        "All relationships carry structural_source (excel formula) and/or "
        "semantic_source (rule/llm + confidence); see section 17 of the design doc."
    )
