"""P4: Formula Semantic Interpretation (Level 5) — MVP Task 3.

The Excel Parser provides the dependency edges; this module only interprets
their economic meaning. It may never create a dependency that the structural
graph does not contain (doc section 11).

Scope is the whole sheet: formulas routinely reference rows in other regions
(e.g. Total Revenue = CCG Revenue + DCAI Revenue), so restricting inputs to
one region's rows would drop real dependencies.
"""
from __future__ import annotations

import json
import re

from llm.client import get_llm
from llm.prompts import SYSTEM_BASE, TASK_FORMULA_INTERPRET
from llm.schemas import FormulaInterpretation
from models.metric import MetricSemantic
from models.relationship import Relationship
from models.workbook import StructuralWorkbook
from openpyxl.utils import get_column_letter
from parser.structural_graph import StructuralGraph


def _detect_operator(formula: str, n_inputs: int) -> str:
    f = formula.upper()
    if f.startswith("SUM(") or "SUM(" in f:
        return "sum"
    if "/" in f and "*" not in f and "+" not in f:
        return "divide"
    if "*" in f:
        return "multiply"
    if "+" in f and "-" not in f:
        return "add"
    if "-" in f:
        return "subtract"
    return "other"


def interpret_formulas(
    wb: StructuralWorkbook,
    sheet_name: str,
    max_col: int,
    metrics: list[MetricSemantic],
    sgraph: StructuralGraph,
    use_llm: bool = True,
) -> list[Relationship]:
    """Interpret every formula row on the sheet into metric relationships."""
    sheet = wb.sheet(sheet_name)
    if not sheet:
        return []

    row_metric = {m.row: m for m in metrics if m.row is not None}
    relationships: dict[tuple[str, str], Relationship] = {}

    for row, metric in sorted(row_metric.items()):
        for col in range(1, max_col + 1):
            a1 = f"{get_column_letter(col)}{row}"
            cell = sheet.cells.get(a1)
            if not cell or not cell.formula:
                continue
            node = f"{sheet_name}!{a1}"
            input_rows = sorted(
                {
                    int(m.group(1))
                    for p in sgraph.predecessors(node)
                    if p.split("!")[0] == sheet_name
                    and (m := re.match(r"[A-Z]+(\d+)", p.split("!")[1]))
                }
            )
            input_metrics = [row_metric[r] for r in input_rows if r in row_metric]
            if not input_metrics:
                continue

            formula = cell.formula
            operator = _detect_operator(formula, len(input_metrics))

            semantic_formula = None
            if operator == "multiply":
                semantic_formula = " x ".join(m.name for m in input_metrics) + f" -> {metric.name}"
            elif operator in ("sum", "add"):
                semantic_formula = " + ".join(m.name for m in input_metrics[:4]) + f" -> {metric.name}"
            elif operator == "subtract":
                semantic_formula = f"{' - '.join(m.name for m in input_metrics[:2])} -> {metric.name}"

            rel_type = "aggregates_into" if operator in ("sum", "add") else "drives"

            for inp in input_metrics:
                key = (inp.name, metric.name)
                relationships[key] = Relationship(
                    source_metric=inp.name,
                    target_metric=metric.name,
                    relationship=rel_type,
                    operator=operator,
                    semantic_formula=semantic_formula,
                    structural_source={"type": "excel_formula", "formula": f"={formula}", "cells": [f"{sheet_name}!{a1}"]},
                    semantic_source={"type": "rule", "confidence": 0.8},
                )

            # LLM refinement of the economic reading (Task 3)
            if use_llm:
                llm = get_llm()
                if llm.available:
                    payload = {
                        "target": {"row": row, "metric": metric.name},
                        "formula": f"={formula}",
                        "inputs": [{"row": m.row, "metric": m.name} for m in input_metrics],
                    }
                    res = llm.structured(
                        FormulaInterpretation,
                        f"{SYSTEM_BASE}\n\n{TASK_FORMULA_INTERPRET}",
                        json.dumps(payload, ensure_ascii=False),
                    )
                    if res and res.semantic_formula:
                        for key in list(relationships):
                            if key[1] == metric.name and key[0] in {m.name for m in input_metrics}:
                                old = relationships[key]
                                relationships[key] = old.model_copy(
                                    update={
                                        "semantic_formula": res.semantic_formula,
                                        "operator": res.operator or old.operator,
                                        "relationship": "aggregates_into" if res.relationship_type == "aggregation" else old.relationship,
                                        "semantic_source": {"type": "llm", "confidence": res.confidence},
                                    }
                                )

    return list(relationships.values())
