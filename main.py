"""Financial Model Semantic Parser — pipeline entry point.

Excel → Structural Parsing → Semantic Extraction → Financial Model IR →
Semantic Graph → Query / AI Reasoning  (doc sections 3, 25, 26)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from graph.semantic_graph import SemanticGraph
from models.financial_model_ir import FinancialModelIR, MetricValue
from models.workbook import StructuralWorkbook
from parser.structural_graph import StructuralGraph
from parser.workbook_loader import load_workbook
from query.model_query import ModelQuery
from semantic.formula_interpreter import interpret_formulas
from semantic.global_reconciler import reconcile
from semantic.metric_extractor import extract_metrics
from semantic.period_parser import forecast_window, parse_period
from semantic.region_detector import detect_regions
from openpyxl.utils import get_column_letter


def build_financial_model(path: str, use_llm: bool = True) -> tuple[FinancialModelIR, SemanticGraph, StructuralWorkbook, StructuralGraph]:
    wb = load_workbook(path)
    sgraph = StructuralGraph(wb)

    metrics = []
    relationships = []
    raw_values: list[tuple[str, int, str, float | None, bool]] = []

    for sheet in wb.sheets:
        regions = detect_regions(wb, sheet.name, use_llm=use_llm)
        # metrics from ALL regions of the sheet: formulas routinely reference
        # rows in other bands (e.g. Total Revenue = CCG Rev + DCAI Rev)
        sheet_regions: list[tuple[object, list]] = []
        for reg in regions:
            ms = extract_metrics(wb, reg, company=None, use_llm=use_llm)
            metrics.extend(ms)
            sheet_regions.append((reg, ms))

        sheet_metrics = [m for _, ms in sheet_regions for m in ms]
        if regions:
            max_col = max(r.max_col for r in regions)
            relationships.extend(
                interpret_formulas(wb, sheet.name, max_col, sheet_metrics, sgraph, use_llm=use_llm)
            )

        # period header -> metric values per column (structural facts)
        sheet_fact = wb.sheet(sheet.name)
        for reg, ms in sheet_regions:
            if not reg.header_row:
                continue
            col_period: dict[int, str] = {}
            for col in range(reg.min_col, reg.max_col + 1):
                p = parse_period(_cell_text(wb, sheet.name, reg.header_row, col))
                if p:
                    col_period[col] = p.raw_label
            for m in ms:
                if m.row is None:
                    continue
                for col, plabel in col_period.items():
                    cell = sheet_fact.cells.get(f"{get_column_letter(col)}{m.row}")
                    if not cell:
                        continue
                    v = cell.raw_value if isinstance(cell.raw_value, (int, float)) else None
                    raw_values.append((sheet.name, m.row, plabel, v, bool(cell.formula)))

    ir = reconcile(wb, metrics, relationships)

    # stamp canonical metric ids onto the extracted values
    id_by_place = {(m.source_sheet, m.row): m.metric_id for m in metrics if m.row is not None}
    seen: set[tuple[str, str]] = set()
    for sheet_name, row, plabel, v, is_formula in raw_values:
        mid = id_by_place.get((sheet_name, row))
        if not mid or (mid, plabel) in seen:
            continue
        seen.add((mid, plabel))
        ir.values.append(MetricValue(metric_id=mid, period=plabel, value=v, is_formula=is_formula))

    ir.periods = _collect_periods(wb)
    ir.forecast_start, ir.forecast_end = forecast_window(ir.periods)

    sg = SemanticGraph(ir)
    return ir, sg, wb, sgraph


def _cell_text(wb: StructuralWorkbook, sheet_name: str, row: int, col: int) -> str:
    sheet = wb.sheet(sheet_name)
    c = sheet.cells.get(f"{get_column_letter(col)}{row}") if sheet else None
    return str(c.display_value).strip() if c and c.display_value else ""


def _collect_periods(wb: StructuralWorkbook) -> list:
    seen: dict[str, object] = {}
    for sheet in wb.sheets:
        for cell in sheet.cells.values():
            if cell.row == 0:
                continue
            if isinstance(cell.raw_value, (int, float)):
                continue
            p = parse_period(cell.display_value or "")
            if p and p.raw_label not in seen:
                seen[p.raw_label] = p
    return list(seen.values())


def main() -> int:
    ap = argparse.ArgumentParser(description="Financial Model Semantic Parser")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_parse = sub.add_parser("parse", help="Parse an xlsx into IR + semantic graph JSON")
    p_parse.add_argument("xlsx")
    p_parse.add_argument("-o", "--out", default="out")

    p_query = sub.add_parser("query", help="Answer an MVP acceptance question")
    p_query.add_argument("xlsx")
    p_query.add_argument("question")

    p_serve = sub.add_parser("serve", help="Run the FastAPI server")
    p_serve.add_argument("xlsx")
    p_serve.add_argument("--port", type=int, default=8000)

    args = ap.parse_args()

    if args.cmd == "parse":
        ir, sg, wb, sgraph = build_financial_model(args.xlsx, use_llm=True)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "financial_model_ir.json").write_text(ir.model_dump_json(indent=2), encoding="utf-8")
        (out / "semantic_graph.json").write_text(json.dumps(sg.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"metrics={len(ir.metrics)} relationships={len(ir.relationships)} segments={[s.name for s in ir.segments]}")
        print(f"written: {out/'financial_model_ir.json'}, {out/'semantic_graph.json'}")
        return 0

    if args.cmd == "query":
        ir, sg, wb, sgraph = build_financial_model(args.xlsx, use_llm=True)
        mq = ModelQuery(ir, sg)
        res = mq.ask(args.question, use_llm=True)
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        return 0

    if args.cmd == "serve":
        import uvicorn

        from app.api import create_app

        uvicorn.run(create_app(args.xlsx), host="127.0.0.1", port=args.port)
        return 0

    return 1


def cli() -> None:  # console_scripts entry
    sys.exit(main())


if __name__ == "__main__":
    main()
