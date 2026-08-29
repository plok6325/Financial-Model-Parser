"""Global Semantic Reconciliation (section 16).

After local extraction, canonicalize metric names, resolve duplicates
("Revenue" vs "Total Revenue" vs "Intel Revenue"), rebuild the
Company -> Segment -> Product -> Metric hierarchy and mint stable ids:
    intel.ccg.client_cpu.units
"""
from __future__ import annotations

import re
from collections import defaultdict

from models.financial_model_ir import Company, FinancialModelIR, Segment
from models.metric import MetricSemantic
from models.workbook import StructuralWorkbook

_STOP = {"total", "intel", "company", "reported", "net", "sum"}


def _slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s or "metric"


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in _STOP}


def canonical_company(wb: StructuralWorkbook, default: str = "Unknown") -> str:
    """Company name from the cover/first sheet text or filename."""
    for sheet in wb.sheets:
        for cell in list(sheet.cells.values())[:60]:
            v = cell.display_value
            if isinstance(v, str) and re.match(r"^[A-Z][A-Za-z0-9&.\- ]{2,40}$", v.strip()):
                low = v.lower()
                if any(k in low for k in ("model", "forecast", "estimates", "research", "company")):
                    continue
                return v.strip().split("\n")[0][:40]
    m = re.match(r"([A-Za-z]+)", wb.path.split("/")[-1].split("\\")[-1])
    return m.group(1).capitalize() if m else default


class GlobalReconciler:
    def __init__(self, company: str) -> None:
        self.company = company

    def metric_id(self, m: MetricSemantic) -> str:
        parts = [_slug(self.company)]
        if m.business_segment:
            parts.append(_slug(m.business_segment))
        name = m.canonical_name or m.name
        parts.append(_slug(name))
        return ".".join(parts)[:120]

    def dedupe(self, metrics: list[MetricSemantic]) -> list[MetricSemantic]:
        """Merge metrics from different regions that share (sheet,row) or the
        same canonical token signature; keep the highest-confidence variant."""
        by_place: dict[tuple[str, int | None], MetricSemantic] = {}
        out: list[MetricSemantic] = []
        for m in sorted(metrics, key=lambda x: -x.confidence):
            key = (m.source_sheet, m.row)
            if key in by_place and m.row is not None:
                continue
            by_place[key] = m
            out.append(m)

        # token-signature merge (Revenue / Total Revenue / Intel Revenue)
        by_sig: dict[frozenset, MetricSemantic] = {}
        final: list[MetricSemantic] = []
        for m in out:
            sig = frozenset(_tokens(m.canonical_name or m.name))
            if not sig:
                final.append(m)
                continue
            hit = by_sig.get(sig)
            if hit is not None and hit.metric_type == m.metric_type:
                if m.confidence > hit.confidence:
                    by_sig[sig] = m
                continue
            by_sig[sig] = m
        return list(by_sig.values()) if by_sig else final

    def assign_ids(self, metrics: list[MetricSemantic]) -> list[MetricSemantic]:
        seen: dict[str, int] = {}
        for m in metrics:
            mid = self.metric_id(m)
            if mid in seen:
                seen[mid] += 1
                mid = f"{mid}.{seen[mid]}"
            else:
                seen[mid] = 0
            m.metric_id = mid
        return metrics

    def segments(self, metrics: list[MetricSemantic]) -> list[Segment]:
        names = {m.business_segment for m in metrics if m.business_segment}
        return [Segment(segment_id=_slug(n), name=n) for n in sorted(names)]


def reconcile(
    wb: StructuralWorkbook,
    metrics: list[MetricSemantic],
    relationships: list,
) -> FinancialModelIR:
    company = canonical_company(wb)
    rec = GlobalReconciler(company)
    metrics = rec.dedupe(metrics)
    metrics = rec.assign_ids(metrics)

    # remap relationship metric names -> canonical ids
    name_to_id = {m.name: m.metric_id for m in metrics}
    canon: list = []
    for r in relationships:
        src = name_to_id.get(r.source_metric, r.source_metric)
        tgt = name_to_id.get(r.target_metric, r.target_metric)
        if src == tgt:
            continue
        canon.append(r.model_copy(update={"source_metric": src, "target_metric": tgt}))

    ir = FinancialModelIR(
        workbook_path=wb.path,
        company=Company(name=company),
        segments=rec.segments(metrics),
        metrics=metrics,
        relationships=canon,
    )
    return ir
