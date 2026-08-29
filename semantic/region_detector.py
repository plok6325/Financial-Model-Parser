"""P2: Region Detection (Level 2).

Never hand a whole sheet to the LLM. First split it into semantic regions
using deterministic signals: section-title rows (bold/short labels), blank-row
gaps, period-header rows, and dependency density. An optional LLM pass
(MVP Task 1) then classifies each candidate region.
"""
from __future__ import annotations

import re

from llm.client import get_llm
from llm.prompts import SYSTEM_BASE, TASK_REGION_CLASSIFY
from llm.schemas import RegionClassification
from models.region import Region
from models.workbook import StructuralWorkbook
from semantic.period_parser import parse_period

_TITLE_MAX_LEN = 60
_KNOWN_TYPES = {"financial_statement", "operating_model", "driver", "assumption", "valuation", "notes", "unknown"}

# keyword -> region_type priors (rule fallback when LLM unavailable)
_KEYWORDS: list[tuple[str, str]] = [
    (r"income statement|profit.?and.?loss|p&l", "financial_statement"),
    (r"balance sheet", "financial_statement"),
    (r"cash flow", "financial_statement"),
    (r"valuation|dcf|per|p/e|ev/ebitda|price target", "valuation"),
    (r"assumption|wacc|tax rate|fx|forex", "assumption"),
    (r"unit|asp|shipment|install|subscriber|wafer|node|driver", "driver"),
    (r"segment|ccg|dcai|nand|client|server|data center", "operating_model"),
    (r"note|comment|source", "notes"),
]

_SEG_HINTS = re.compile(r"\b(CCG|DCAI|NEX|Mobileye|Altera|Client|Server|Data Center|AI)\b", re.IGNORECASE)


def _row_label(wb: StructuralWorkbook, sheet_name: str, row: int, max_col: int) -> str:
    sheet = wb.sheet(sheet_name)
    if not sheet:
        return ""
    # first non-empty display value among the first few columns
    from openpyxl.utils import get_column_letter

    for col in range(1, min(max_col, 6) + 1):
        c = sheet.cells.get(f"{get_column_letter(col)}{row}")
        if c and c.display_value:
            return str(c.display_value).strip()
    return ""


def _row_is_data(wb: StructuralWorkbook, sheet_name: str, row: int, min_col: int, max_col: int) -> bool:
    sheet = wb.sheet(sheet_name)
    if not sheet:
        return False
    from openpyxl.utils import get_column_letter

    for col in range(min_col, max_col + 1):
        c = sheet.cells.get(f"{get_column_letter(col)}{row}")
        if c and (isinstance(c.raw_value, (int, float)) or c.formula):
            return True
    return False


def detect_regions(wb: StructuralWorkbook, sheet_name: str, use_llm: bool = True) -> list[Region]:
    """Split one sheet into row-band regions anchored at section titles."""
    sheet = wb.sheet(sheet_name)
    if not sheet:
        return []

    max_row = max((c.row for c in sheet.cells.values()), default=0)
    max_col = max((c.col for c in sheet.cells.values()), default=0)
    if max_row == 0:
        return []

    # 1) section-title rows: bold-ish label with no numeric data on the row
    title_rows: list[tuple[int, str]] = []
    for row in range(1, max_row + 1):
        label = _row_label(wb, sheet_name, row, max_col)
        if not label or len(label) > _TITLE_MAX_LEN:
            continue
        if _row_is_data(wb, sheet_name, row, 1, max_col):
            continue
        first = None
        from openpyxl.utils import get_column_letter

        for col in range(1, min(max_col, 6) + 1):
            c = sheet.cells.get(f"{get_column_letter(col)}{row}")
            if c and c.display_value:
                first = c
                break
        bold = bool(first and first.bold)
        # A lone bold/short label is a title; every short label row without
        # data is treated as a band separator (conservative).
        if bold or len(label) < 40:
            title_rows.append((row, label))

    if not title_rows:
        title_rows = [(1, sheet_name)]

    # 2) build bands: from each title row to the next title row
    regions: list[Region] = []
    last_empty_title: str | None = None
    for i, (start, title) in enumerate(title_rows):
        end = title_rows[i + 1][0] - 1 if i + 1 < len(title_rows) else max_row
        if end < start:
            end = start
        has_data = any(_row_is_data(wb, sheet_name, r, 1, max_col) for r in range(start + 1, end + 1)) or _row_is_data(wb, sheet_name, start, 1, max_col)
        if not has_data:
            # remember the section heading (e.g. "CCG") for the next data band,
            # which often starts at its repeated header row
            if title.lower() not in ("metric", ""):
                last_empty_title = title
            continue
        from openpyxl.utils import get_column_letter

        eff_title = title
        if title.lower() in ("metric", "") and last_empty_title:
            eff_title = last_empty_title
        seg = _SEG_HINTS.search(eff_title)
        regions.append(
            Region(
                region_id=f"{sheet_name}#{start}",
                sheet=sheet_name,
                range=f"A{start}:{get_column_letter(max_col)}{end}",
                min_row=start,
                max_row=end,
                min_col=1,
                max_col=max_col,
                title=eff_title,
                entity=seg.group(1).upper() if seg else None,
                evidence=["title_row", "band_split"],
            )
        )

    # 3) find the period header row inside each band
    for reg in regions:
        for row in range(reg.min_row, min(reg.max_row, reg.min_row + 12) + 1):
            labels = [_header_label(wb, sheet_name, row, c) for c in range(reg.min_col, reg.max_col + 1)]
            hits = sum(1 for l in labels if parse_period(l))
            if hits >= 3:
                reg.header_row = row
                reg.evidence.append(f"period_header_row={row} ({hits} period labels)")
                break

    # 4) classify: LLM (Task 1) with rule fallback
    for reg in regions:
        reg.region_type = _rule_region_type(reg.title or "")
        reg.confidence = 0.5 if reg.region_type != "unknown" else 0.2

    if use_llm:
        llm = get_llm()
        if llm.available:
            for reg in regions:
                res = llm.structured(
                    RegionClassification,
                    f"{SYSTEM_BASE}\n\n{TASK_REGION_CLASSIFY}",
                    _region_prompt(wb, reg),
                )
                if res and res.region_type in _KNOWN_TYPES:
                    reg.region_type = res.region_type
                    reg.title = res.title or reg.title
                    reg.entity = res.entity or reg.entity
                    reg.confidence = res.confidence
                    reg.evidence.append("llm_classified")

    return regions


def _header_label(wb: StructuralWorkbook, sheet_name: str, row: int, col: int) -> str:
    from openpyxl.utils import get_column_letter

    sheet = wb.sheet(sheet_name)
    c = sheet.cells.get(f"{get_column_letter(col)}{row}") if sheet else None
    return str(c.display_value).strip() if c and c.display_value else ""


def _region_prompt(wb: StructuralWorkbook, reg: Region) -> str:
    lines = [f"Sheet: {reg.sheet}", f"Range: {reg.range}", f"Section title: {reg.title}"]
    sheet = wb.sheet(reg.sheet)
    from openpyxl.utils import get_column_letter

    for row in range(reg.min_row, min(reg.max_row, reg.min_row + 25) + 1):
        vals = []
        for col in range(reg.min_col, min(reg.max_col, reg.min_col + 8) + 1):
            c = sheet.cells.get(f"{get_column_letter(col)}{row}") if sheet else None
            v = c.display_value if c else None
            if v is not None:
                vals.append(f"{get_column_letter(col)}{row}={v}")
        if vals:
            lines.append(" | ".join(vals))
    return "\n".join(lines)


def _rule_region_type(title: str) -> str:
    t = title.lower()
    for pat, rtype in _KEYWORDS:
        if re.search(pat, t):
            return rtype
    return "unknown"
