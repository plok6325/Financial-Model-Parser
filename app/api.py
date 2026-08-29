"""FastAPI surface over the parsed model (thin wrapper around ModelQuery)."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query

from graph.semantic_graph import SemanticGraph
from main import build_financial_model
from query.model_query import ModelQuery
from query.llm_tools import TOOL_SPECS, dispatch


def create_app(xlsx_path: str) -> FastAPI:
    ir, sg, wb, sgraph = build_financial_model(xlsx_path, use_llm=True)
    mq = ModelQuery(ir, sg)

    app = FastAPI(title="Financial Model Semantic Parser", version="0.1.0")

    @app.get("/tools")
    def tools() -> list[dict]:
        return TOOL_SPECS

    @app.get("/workbook")
    def workbook() -> dict:
        return mq.get_workbook_summary()

    @app.get("/tools/{name}")
    def tool(name: str, args: str = Query(default="{}", description="JSON args")) -> object:
        import json

        try:
            return dispatch(mq, name, json.loads(args))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/ask")
    def ask(q: str) -> dict:
        return mq.ask(q, use_llm=True)

    return app
