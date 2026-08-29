"""Period / time semantics (Level 4). Parsed by pure Python rules (P1)."""
from __future__ import annotations

from pydantic import BaseModel


class Period(BaseModel):
    raw_label: str
    fiscal_year: int | None = None
    fiscal_quarter: int | None = None
    period_type: str = "unknown"  # quarter | fiscal_year | calendar_year | unknown
    status: str = "unknown"  # actual | estimate | guidance | consensus | unknown
