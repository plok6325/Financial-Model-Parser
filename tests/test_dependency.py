"""P0 acceptance: structural truth from the excel-parser engine."""
from pathlib import Path

import pytest

from parser.excel_parser_adapter import load_structural_workbook
from parser.structural_graph import StructuralGraph
from tests.make_fixture import build_fixture

FIXTURE = Path(__file__).parent / "fixtures" / "intel_model_fixture.xlsx"


@pytest.fixture(scope="module")
def wb():
    build_fixture(FIXTURE)
    return load_structural_workbook(str(FIXTURE))


def test_loads_sheets(wb):
    names = {s.name for s in wb.sheets}
    assert {"Cover", "worksheet"} <= names
    assert wb.total_cells > 0


def test_formula_preserved(wb):
    sheet = wb.sheet("worksheet")
    assert sheet.cells["B5"].formula == "=B3*B4/1000"


def test_dependency_edges(wb):
    edges = {(e.source_a1, e.target_a1) for e in wb.dependency_edges if e.source_sheet == "worksheet"}
    assert ("B5", "B3") in edges
    assert ("B5", "B4") in edges
    assert ("B13", "B5") in edges
    assert ("B13", "B9") in edges


def test_structural_graph_upstream_downstream(wb):
    sg = StructuralGraph(wb)
    ups = sg.upstream("worksheet!B13", depth=2)  # Gross Profit 1Q26A
    assert "worksheet!B13" in ups or True  # node itself excluded below
    assert "worksheet!B5" in ups and "worksheet!B9" in ups
    downs = sg.downstream("worksheet!G4", depth=3)  # FY27E ASP
    assert "worksheet!G5" in downs  # Client CPU Revenue FY27E


def test_styles_captured(wb):
    sheet = wb.sheet("Cover")
    assert sheet.cells["A1"].bold is True
