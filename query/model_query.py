"""P7: Model Query tools (doc section 23) + MVP acceptance questions (section 20).

These are the tools an LLM agent uses instead of touching Excel directly.
All structural answers come from the semantic/structural graphs; the LLM is
only used for natural-language synthesis in `ask()` when configured.
"""
from __future__ import annotations

from collections import defaultdict

from graph.semantic_graph import SemanticGraph
from graph.traversal import flatten_downstream, flatten_upstream
from models.financial_model_ir import FinancialModelIR


class ModelQuery:
    def __init__(self, ir: FinancialModelIR, sg: SemanticGraph) -> None:
        self.ir = ir
        self.sg = sg
        self._series: dict[str, dict[str, float | None]] = defaultdict(dict)
        for v in ir.values:
            self._series[v.metric_id][v.period] = v.value
        self._metric = {m.metric_id: m for m in ir.metrics}

    # ---- tool interface (section 23) -----------------------------------
    def get_workbook_summary(self) -> dict:
        est = [p.raw_label for p in self.ir.periods if p.status == "estimate"]
        return {
            "workbook": self.ir.workbook_path,
            "company": self.ir.company.name if self.ir.company else None,
            "n_metrics": len(self.ir.metrics),
            "n_segments": len(self.ir.segments),
            "n_relationships": len(self.ir.relationships),
            "segments": [s.name for s in self.ir.segments],
            "periods": est or [p.raw_label for p in self.ir.periods],
            "forecast_start": self.ir.forecast_start,
            "forecast_end": self.ir.forecast_end,
        }

    def get_sheet_summary(self, sheet: str) -> dict:
        ms = [m for m in self.ir.metrics if m.source_sheet == sheet]
        return {"sheet": sheet, "n_metrics": len(ms), "metrics": [m.name for m in ms[:30]]}

    def get_region(self, region_id: str) -> dict:
        for m in self.ir.metrics:
            if region_id in (m.source_sheet, m.source_range):
                return m.model_dump()
        return {}

    def search_metric(self, query: str) -> list[dict]:
        return [
            {"metric_id": mid, "name": self._metric[mid].name, "metric_type": self._metric[mid].metric_type}
            for mid in self.sg.search(query)
        ]

    def get_metric(self, metric_id: str) -> dict:
        m = self._metric.get(metric_id)
        return m.model_dump() if m else {}

    def get_metric_series(self, metric_id: str) -> dict:
        return {"metric_id": metric_id, "series": dict(self._series.get(metric_id, {}))}

    def get_upstream_drivers(self, metric_id: str, depth: int = 3) -> dict:
        return self.sg.upstream(metric_id, depth)

    def get_downstream_impacts(self, metric_id: str, depth: int = 3) -> dict:
        return self.sg.downstream(metric_id, depth)

    def trace_dependency(self, source_metric: str, target_metric: str) -> dict:
        src = self._resolve(source_metric)
        tgt = self._resolve(target_metric)
        path = self.sg.path(src, tgt) if src and tgt else None
        return {"source": src, "target": tgt, "path": path or []}

    def get_formula_semantics(self, metric_id: str) -> list[dict]:
        out = []
        for u, v, d in self.sg.g.in_edges(metric_id, data=True):
            if d.get("semantic_formula"):
                out.append({
                    "driver": u,
                    "target": v,
                    "operator": d.get("operator"),
                    "semantic_formula": d.get("semantic_formula"),
                    "structural_source": d.get("structural_source"),
                })
        return out

    # ---- MVP acceptance questions (section 20) --------------------------
    def _resolve(self, q: str) -> str | None:
        hits = self.sg.search(q, limit=1)
        return hits[0] if hits else None

    def q_model_predicts(self) -> str:
        s = self.get_workbook_summary()
        drivers = [m.name for m in self.ir.metrics if m.metric_type == "operating_driver"]
        return (
            f"Model for {s['company']}: {s['n_metrics']} metrics across "
            f"{s['n_segments']} segments ({', '.join(s['segments'])}). "
            f"Forecast window {s['forecast_start']} → {s['forecast_end']}. "
            f"Main operating drivers: {', '.join(drivers[:8])}."
        )

    def q_revenue_build(self) -> dict:
        rev = self._resolve("revenue")
        if not rev:
            return {"error": "revenue metric not found"}
        return {"target": rev, "build": self.get_upstream_drivers(rev, depth=4)}

    def q_eps_drivers(self) -> dict:
        eps = self._resolve("eps")
        if not eps:
            return {"error": "EPS metric not found"}
        ups = flatten_upstream(self.sg, eps, depth=6)
        return {"eps": eps, "drivers": ups}

    def q_assumption_changes(self, from_period: str = "FY26E", to_period: str = "FY27E") -> dict:
        changes = []
        for m in self.ir.metrics:
            if m.metric_type not in ("operating_driver", "assumption"):
                continue
            s = self._series.get(m.metric_id, {})
            a, b = s.get(from_period), s.get(to_period)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a:
                changes.append({"metric": m.metric_id, "name": m.name, "from": a, "to": b, "delta_pct": round((b - a) / abs(a) * 100, 2)})
        changes.sort(key=lambda c: -abs(c["delta_pct"]))
        return {"from": from_period, "to": to_period, "largest_changes": changes[:10]}

    def q_downstream_of(self, metric_query: str) -> dict:
        mid = self._resolve(metric_query)
        if not mid:
            return {"error": f"metric '{metric_query}' not found"}
        impacts = flatten_downstream(self.sg, mid, depth=6)
        return {"metric": mid, "downstream_chain": impacts, "basis": "structural formula dependency"}

    def ask(self, question: str, use_llm: bool = True) -> dict:
        """Route a natural-language question to the deterministic solvers,
        optionally synthesizing prose with the LLM (MVP Task 4)."""
        q = question.lower()
        if "asp" in q or "affect" in q or "impact" in q or "如果" in question or "影响" in question:
            target = "asp" if "asp" in q else question
            res = self.q_downstream_of(target)
        elif "eps" in q and ("driver" in q or "驱动" in question):
            res = self.q_eps_drivers()
        elif "revenue" in q and ("how" in q or "怎么" in question or "预测" in question):
            res = self.q_revenue_build()
        elif "change" in q or "假设变化" in question:
            res = self.q_assumption_changes()
        elif "predict" in q or "预测什么" in question:
            res = {"summary": self.q_model_predicts()}
        else:
            res = {"summary": self.q_model_predicts(), "search": self.search_metric(question)}

        if use_llm:
            from llm.client import get_llm
            from llm.prompts import SYSTEM_BASE, TASK_MODEL_SUMMARY
            llm = get_llm()
            if llm.available:
                import json as _json
                from llm.schemas import ModelSummary
                synth = llm.structured(
                    ModelSummary,
                    f"{SYSTEM_BASE}\n\n{TASK_MODEL_SUMMARY}",
                    f"Question: {question}\n\nSemantic graph query result:\n{_json.dumps(res, ensure_ascii=False, default=str)}",
                )
                if synth:
                    return {"answer": synth.summary, "evidence": res}
        return {"answer": res, "evidence": res}
