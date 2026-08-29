"""Level 1: Sheet semantic classification (rules + optional LLM)."""
from __future__ import annotations

import re

from llm.client import get_llm
from llm.prompts import SYSTEM_BASE, TASK_SHEET_CLASSIFY
from llm.schemas import SheetClassification
from models.workbook import StructuralWorkbook

_RULES: list[tuple[str, str]] = [
    (r"cover|title|disclaimer", "cover"),
    (r"income.?statement|is\b|p&l|profit", "income_statement"),
    (r"balance.?sheet|bs\b", "balance_sheet"),
    (r"cash.?flow|cf\b", "cash_flow"),
    (r"valuation|dcf|comps|target", "valuation"),
    (r"assumption|drivers?|inputs", "assumptions"),
    (r"worksheet|model|operating", "operating_model"),
    (r"segment|kpi|breakdown", "segment_model"),
    (r"raw|data|source", "raw_data"),
    (r"note|update|change", "update_notes"),
]


def classify_sheet(wb: StructuralWorkbook, sheet_name: str, use_llm: bool = True) -> SheetClassification:
    sheet = wb.sheet(sheet_name)
    labels: list[str] = []
    formulas = 0
    if sheet:
        for c in list(sheet.cells.values())[:400]:
            if c.display_value and len(str(c.display_value)) > 2:
                labels.append(str(c.display_value))
            if c.formula:
                formulas += 1
    text = " | ".join(labels[:80]).lower()

    stype = "unknown"
    for pat, t in _RULES:
        if re.search(pat, text):
            stype = t
            break
    conf = 0.4 if stype != "unknown" else 0.2
    if formulas > 20:
        conf = min(conf + 0.1, 0.6)

    res = SheetClassification(sheet=sheet_name, semantic_type=stype, confidence=conf)

    if use_llm:
        llm = get_llm()
        if llm.available:
            sample = "\n".join(labels[:120])
            r = llm.structured(
                SheetClassification,
                f"{SYSTEM_BASE}\n\n{TASK_SHEET_CLASSIFY}",
                f"Sheet name: {sheet_name}\nNumber of formulas: {formulas}\n\nSample cell text:\n{sample}",
            )
            if r and r.semantic_type != "unknown":
                res = r
    return res
