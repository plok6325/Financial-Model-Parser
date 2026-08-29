"""P3: Metric Extraction (Level 3) — MVP Task 2.

For each region, map data rows to MetricSemantic. LLM structured output is
used when configured; otherwise a deterministic rule engine provides the
fallback interpretation. Neither path may invent facts: labels/units come
from the sheet, segments come from the region context.
"""
from __future__ import annotations

import json
import re

from llm.client import get_llm
from llm.prompts import SYSTEM_BASE, TASK_METRIC_EXTRACTION
from llm.schemas import MetricExtraction
from models.metric import MetricSemantic
from models.region import Region
from models.workbook import StructuralWorkbook
from openpyxl.utils import get_column_letter

_UNIT_PATTERNS = [
    (r"\(\s*\$?\s*mn?\s*\)|\(\$m\)|in\s+\$m", "$M"),
    (r"\(\s*%\s*\)|% of|margin|growth|chg", "%"),
    (r"\(\s*x\s*\)|multiple|p/e|ev/", "x"),
    (r"units?\b|shipments?|install", "million units"),
    (r"asp|price", "$"),
    (r"eps\b", "$"),
    (r"shares?\b", "million shares"),
]

_TYPE_RULES: list[tuple[str, str]] = [
    (r"\bunits?\b|\basp\b|shipments?", "operating_driver"),
    (r"gross margin|operating margin|opm|gross gm", "margin"),
    (r"growth|yoy|chg|delta", "growth_rate"),
    (r"\beps\b|diluted eps", "calculated_metric"),
    (r"share count|diluted shares|shares?", "share_count"),
    (r"tax", "tax_metric"),
    (r"capex|opex|rd\b|r&d|sg&a", "financial_statement"),
    (r"revenue|sales|net income|ebit|ebitda|gross profit|operating income", "financial_statement"),
    (r"total", "subtotal"),
    (r"price target|pe\b|multiple|ev/ebitda", "valuation_metric"),
    (r"wacc|fx rate|tax rate|assumption", "assumption"),
]

_HEADER_NOISE = re.compile(r"^(total\s+)?(fy|cy|c)?\d{2,4}(e|a)?$|^(q[1-4])", re.IGNORECASE)


def _region_row_labels(wb: StructuralWorkbook, reg: Region) -> list[tuple[int, str]]:
    sheet = wb.sheet(reg.sheet)
    out: list[tuple[int, str]] = []
    if not sheet:
        return out
    for row in range(reg.min_row, reg.max_row + 1):
        label = ""
        for col in range(1, min(reg.max_col, 6) + 1):
            c = sheet.cells.get(f"{get_column_letter(col)}{row}")
            if c and c.display_value:
                label = str(c.display_value).strip()
                break
        out.append((row, label))
    return out


def _row_has_data(wb: StructuralWorkbook, reg: Region, row: int) -> bool:
    sheet = wb.sheet(reg.sheet)
    if not sheet:
        return False
    for col in range(1, reg.max_col + 1):
        c = sheet.cells.get(f"{get_column_letter(col)}{row}")
        if c and isinstance(c.raw_value, (int, float)):
            return True
        if c and c.formula:
            return True
    return False


def extract_metrics(wb: StructuralWorkbook, reg: Region, company: str | None, use_llm: bool = True) -> list[MetricSemantic]:
    rows = _region_row_labels(wb, reg)
    candidates = [(r, l) for r, l in rows if l and not _HEADER_NOISE.match(l)]

    metrics: dict[int, MetricSemantic] = {}

    # ---- rule engine (always runs; provides the floor + rationale) ----
    for row, label in candidates:
        if not _row_has_data(wb, reg, row):
            continue
        mtype, unit = _rule_metric(label)
        metrics[row] = MetricSemantic(
            name=label,
            metric_type=mtype,
            company=company,
            business_segment=reg.entity,
            unit=unit,
            source_sheet=reg.sheet,
            source_range=f"{get_column_letter(1)}{row}",
            row=row,
            confidence=0.55 if mtype != "unknown" else 0.3,
            rationale="rule: label keyword match",
        )

    # ---- LLM refinement (MVP Task 2) ----
    if use_llm:
        llm = get_llm()
        if llm.available:
            payload = {
                "region_title": reg.title,
                "region_type": reg.region_type,
                "entity": reg.entity,
                "header_row": reg.header_row,
                "rows": [{"row": r, "label": l} for r, l in candidates],
            }
            res = llm.structured(
                MetricExtraction,
                f"{SYSTEM_BASE}\n\n{TASK_METRIC_EXTRACTION}",
                json.dumps(payload, ensure_ascii=False),
            )
            if res:
                for mr in res.rows:
                    if not mr.is_metric or mr.row not in metrics:
                        continue
                    base = metrics[mr.row]
                    metrics[mr.row] = MetricSemantic(
                        name=mr.name or base.name,
                        canonical_name=mr.canonical_name,
                        metric_type=mr.metric_type if mr.metric_type != "unknown" else base.metric_type,
                        company=company,
                        business_segment=mr.business_segment or reg.entity,
                        unit=mr.unit or base.unit,
                        source_sheet=reg.sheet,
                        source_range=f"{get_column_letter(1)}{mr.row}",
                        row=mr.row,
                        confidence=max(base.confidence, mr.confidence) if mr.confidence else base.confidence,
                        rationale=mr.rationale or "llm",
                    )

    return list(metrics.values())


def _rule_metric(label: str) -> tuple[str, str | None]:
    low = label.lower()
    mtype = "unknown"
    for pat, t in _TYPE_RULES:
        if re.search(pat, low):
            mtype = t
            break
    unit = None
    for pat, u in _UNIT_PATTERNS:
        if re.search(pat, low):
            unit = u
            break
    return mtype, unit
