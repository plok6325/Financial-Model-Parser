"""Convenience loader: returns the StructuralWorkbook (and caches per path)."""
from __future__ import annotations

from functools import lru_cache

from models.workbook import StructuralWorkbook
from parser.excel_parser_adapter import load_structural_workbook


@lru_cache(maxsize=8)
def load_workbook(path: str) -> StructuralWorkbook:
    return load_structural_workbook(path)
