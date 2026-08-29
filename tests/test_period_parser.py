"""P1 acceptance: period parser must handle sell-side labels with pure rules."""
from semantic.period_parser import forecast_window, parse_period, parse_periods


def test_quarter_estimate():
    p = parse_period("3Q26E")
    assert p and p.fiscal_year == 2026 and p.fiscal_quarter == 3
    assert p.period_type == "quarter" and p.status == "estimate"


def test_quarter_actual():
    p = parse_period("2Q26A")
    assert p and p.status == "actual" and p.fiscal_quarter == 2


def test_fiscal_year():
    p = parse_period("FY27E")
    assert p and p.period_type == "fiscal_year" and p.fiscal_year == 2027 and p.status == "estimate"


def test_calendar_year():
    p = parse_period("2027E")
    assert p and p.fiscal_year == 2027 and p.period_type == "calendar_year"


def test_non_period_labels():
    for lab in ("Revenue", "Gross Margin", "Total", "", "Client CPU Units"):
        assert parse_period(lab) is None


def test_batch_and_window():
    ps = parse_periods(["1Q26A", "FY26E", "FY27E", "Revenue"])
    labels = {p.raw_label for p in ps}
    assert labels == {"1Q26A", "FY26E", "FY27E"}
    assert forecast_window(ps) == ("FY26E", "FY27E")
