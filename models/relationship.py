"""Relationships between metrics, with full provenance (section 17)."""
from __future__ import annotations

from pydantic import BaseModel


class Relationship(BaseModel):
    source_metric: str
    target_metric: str
    relationship: str  # drives | calculated_from | aggregates_into | belongs_to | reported_as | estimated_for
    operator: str | None = None  # multiply | add | subtract | divide | sum | other
    semantic_formula: str | None = None
    structural_source: dict | None = None  # {"type": "excel_formula", "formula": "=DP391*DP394/1000", "cells": [...]}
    semantic_source: dict | None = None  # {"type": "llm"|"rule", "confidence": 0.99}
