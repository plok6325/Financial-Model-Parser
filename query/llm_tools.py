"""Tool-facing wrappers so an LLM agent can call ModelQuery as MCP/JSON tools."""
from __future__ import annotations

import inspect

from query.model_query import ModelQuery

TOOL_SPECS = [
    {"name": "get_workbook_summary", "description": "Overview: company, segments, periods, metric count."},
    {"name": "get_sheet_summary", "description": "Metrics found on one sheet.", "params": ["sheet"]},
    {"name": "get_region", "description": "Region / metric lookup by sheet or range.", "params": ["region_id"]},
    {"name": "search_metric", "description": "Search metrics by name.", "params": ["query"]},
    {"name": "get_metric", "description": "Full semantic of one metric.", "params": ["metric_id"]},
    {"name": "get_metric_series", "description": "Values by period label.", "params": ["metric_id"]},
    {"name": "get_upstream_drivers", "description": "What feeds this metric.", "params": ["metric_id", "depth"]},
    {"name": "get_downstream_impacts", "description": "What this metric feeds.", "params": ["metric_id", "depth"]},
    {"name": "trace_dependency", "description": "Path between two metrics.", "params": ["source_metric", "target_metric"]},
    {"name": "get_formula_semantics", "description": "Economic reading of the formulas feeding a metric.", "params": ["metric_id"]},
]


def dispatch(mq: ModelQuery, name: str, args: dict) -> object:
    fn = getattr(mq, name, None)
    if not callable(fn):
        raise ValueError(f"unknown tool {name}")
    sig = inspect.signature(fn)
    kwargs = {k: v for k, v in args.items() if k in sig.parameters}
    return fn(**kwargs)
