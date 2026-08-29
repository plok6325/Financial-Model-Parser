"""Generate a small Intel-like sell-side model fixture (tests/fixtures)."""
from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Font


def build_fixture(path: str | Path) -> Path:
    wb = openpyxl.Workbook()

    cover = wb.active
    cover.title = "Cover"
    cover["A1"] = "Intel Corporation"
    cover["A1"].font = Font(bold=True, size=16)
    cover["A2"] = "Equity Research Financial Model"
    cover["A3"] = "FY26E - FY29E"

    ws = wb.create_sheet("worksheet")
    bold = Font(bold=True)

    def header(row: int) -> None:
        labels = ["Metric", "1Q26A", "2Q26A", "3Q26E", "4Q26E", "FY26E", "FY27E"]
        for i, lab in enumerate(labels, start=1):
            c = ws.cell(row=row, column=i, value=lab)
            c.font = bold

    # --- CCG section ---
    ws["A1"] = "CCG"; ws["A1"].font = bold
    header(2)
    ws["A3"] = "Client CPU Units";  ws["B3"] = 50; ws["C3"] = 52; ws["D3"] = 55; ws["E3"] = 58
    ws["F3"] = "=B3+C3+D3+E3"; ws["G3"] = 230
    ws["A4"] = "Client CPU ASP ($)"
    ws["B4"] = 120; ws["C4"] = 121; ws["D4"] = 125; ws["E4"] = 126; ws["F4"] = 123; ws["G4"] = 128
    ws["A5"] = "Client CPU Revenue"
    for col in "BCDE":
        ws[f"{col}5"] = f"={col}3*{col}4/1000"
    ws["F5"] = "=B5+C5+D5+E5"; ws["G5"] = "=G3*G4/1000"

    # --- DCAI section ---
    ws["A7"] = "DCAI"; ws["A7"].font = bold
    header(8)
    ws["A9"] = "DCAI Revenue"
    ws["B9"] = 40; ws["C9"] = 41; ws["D9"] = 44; ws["E9"] = 47; ws["F9"] = 172; ws["G9"] = 190

    # --- Financials section ---
    ws["A11"] = "Financials"; ws["A11"].font = bold
    header(12)
    ws["A13"] = "Total Revenue"
    for col in "BCDEFG":
        ws[f"{col}13"] = f"={col}5+{col}9"
    ws["A14"] = "Gross Margin %"
    for col, v in zip("BCDEFG", [0.55, 0.56, 0.56, 0.57, 0.56, 0.58]):
        ws[f"{col}14"] = v
    ws["A15"] = "Gross Profit"
    for col in "BCDEFG":
        ws[f"{col}15"] = f"={col}13*{col}14"
    ws["A16"] = "Diluted Shares"
    for col, v in zip("BCDEFG", [432, 431, 430, 429, 428, 425]):
        ws[f"{col}16"] = v
    ws["A17"] = "EPS"
    for col in "BCDEFG":
        ws[f"{col}17"] = f"={col}15*1000/{col}16"

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


if __name__ == "__main__":
    here = Path(__file__).parent
    print(build_fixture(here / "fixtures" / "intel_model_fixture.xlsx"))
