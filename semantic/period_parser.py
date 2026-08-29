"""P1: Period / time semantic parser — pure Python rules, no LLM.

Handles sell-side model labels such as:
    1Q26  2Q26A  3Q26E  4Q26G  FY27E  2027E  FY26  C2027  Q1'27E  3Q26 EST
"""
from __future__ import annotations

import re

from models.period import Period

_STATUS_TOKENS = {
    "A": "actual", "ACT": "actual",
    "E": "estimate", "EST": "estimate", "EST.": "estimate",
    "G": "guidance", "GUID": "guidance",
    "C": "consensus", "CONS": "consensus",
}

# e.g. 3Q26E / 1Q'27 / Q3-2026A
_Q_RE = re.compile(
    r"""^(?:C?)?(?P<q>[1-4])?\s*Q\s*['’\-]?(?P<yr>\d{2,4})(?P<st>[A-Za-z.]{0,4})$""",
    re.IGNORECASE,
)
# e.g. FY27E / FY2027 / 2027E / C2027 / CY27E
_Y_RE = re.compile(
    r"""^(?:(?P<pre>fy|cy|c|cal)\s*['’\-]?)?(?P<yr>\d{2,4})(?P<st>[A-Za-z.]{0,4})$""",
    re.IGNORECASE,
)


def _full_year(yr: str) -> int:
    y = int(yr)
    if y < 100:
        y = 2000 + y
    return y


def _status(token: str) -> str:
    if not token:
        return "unknown"
    t = token.strip(".").upper()
    return _STATUS_TOKENS.get(t, "unknown")


def parse_period(label: str) -> Period | None:
    """Parse one column/row header label into a Period. None if not a period."""
    if label is None:
        return None
    s = str(label).strip()
    if not s or len(s) > 12:
        return None

    m = _Q_RE.match(s)
    if m and m.group("q"):
        st = _status(m.group("st") or "")
        return Period(
            raw_label=s,
            fiscal_year=_full_year(m.group("yr")),
            fiscal_quarter=int(m.group("q")),
            period_type="quarter",
            status=st,
        )

    m = _Y_RE.match(s)
    if m:
        pre = (m.group("pre") or "").lower()
        if not pre and not m.group("yr").isdigit():
            return None
        st = _status(m.group("st") or "")
        ptype = "fiscal_year" if pre == "fy" else ("calendar_year" if pre in ("cy", "c", "cal") else "calendar_year")
        # A bare label like "Revenue" won't match (letters before digits).
        return Period(raw_label=s, fiscal_year=_full_year(m.group("yr")), period_type=ptype, status=st)

    return None


def parse_periods(labels: list[str]) -> list[Period]:
    out = []
    for lab in labels:
        p = parse_period(lab)
        if p:
            out.append(p)
    return out


def infer_status_from_format(number_format: str | None, label_status: str) -> str:
    """Fallback status hint: many models color/bold estimates; here we only
    combine label status with unknown default."""
    return label_status if label_status != "unknown" else "unknown"


def forecast_window(periods: list[Period]) -> tuple[str | None, str | None]:
    """(forecast_start, forecast_end) from estimate-status periods."""
    est = [p for p in periods if p.status == "estimate"]
    if not est:
        est = periods
    if not est:
        return None, None
    ordered = sorted(est, key=lambda p: (p.fiscal_year or 0, p.fiscal_quarter or 0))
    return ordered[0].raw_label, ordered[-1].raw_label
