"""P3-P7 acceptance: full pipeline on the fixture, rule engine only (no LLM)."""
from pathlib import Path

import pytest

from graph.traversal import flatten_downstream, flatten_upstream
from main import build_financial_model
from query.model_query import ModelQuery
from tests.make_fixture import build_fixture

FIXTURE = Path(__file__).parent / "fixtures" / "intel_model_fixture.xlsx"


@pytest.fixture(scope="module")
def mq():
    build_fixture(FIXTURE)
    ir, sg, wb, sgraph = build_financial_model(str(FIXTURE), use_llm=False)
    return ModelQuery(ir, sg), ir


def test_company_and_metrics(mq):
    mqo, ir = mq
    assert ir.company and "Intel" in ir.company.name
    names = {m.name for m in ir.metrics}
    assert "Client CPU Units" in names
    assert "Client CPU ASP ($)" in names or "Client CPU ASP" in names
    assert "EPS" in names


def test_driver_formula_units_x_asp(mq):
    mqo, ir = mq
    units = mqo._resolve("client cpu units")
    rev = mqo._resolve("client cpu revenue")
    assert units and rev
    rels = [r for r in ir.relationships if r.source_metric == units and r.target_metric == rev]
    assert rels, "Units -> Revenue relationship missing"
    r = rels[0]
    assert r.relationship in ("drives", "calculated_from")
    assert r.structural_source and "excel_formula" in r.structural_source["type"]


def test_mvp_q2_revenue_build(mq):
    mqo, _ = mq
    res = mqo.q_revenue_build()
    assert "total_revenue" in res["target"].lower().replace(".", "_")
    ups = flatten_upstream(mqo.sg, res["target"], depth=4)
    # business decomposition: segment revenue feeds total revenue
    assert any("client_cpu_revenue" in u.lower() for u in ups)
    assert any("dcai_revenue" in u.lower() for u in ups)


def test_mvp_q3_eps_drivers(mq):
    mqo, _ = mq
    res = mqo.q_eps_drivers()
    ups = " ".join(res["drivers"]).lower().replace("_", " ")
    for expected in ("revenue", "gross profit", "diluted shares"):
        assert expected in ups, f"missing {expected} in EPS upstream: {ups}"


def test_mvp_q5_asp_downstream(mq):
    mqo, _ = mq
    res = mqo.q_downstream_of("asp")
    chain = " ".join(res["downstream_chain"]).lower()
    assert "revenue" in chain
    assert res["basis"].startswith("structural")


def test_metric_series_values(mq):
    mqo, _ = mq
    asp = mqo._resolve("client cpu asp")
    series = mqo.get_metric_series(asp)["series"]
    assert series.get("FY27E") == 128
    assert series.get("1Q26A") == 120


def test_formula_semantics_present(mq):
    mqo, _ = mq
    rev = mqo._resolve("client cpu revenue")
    sems = mqo.get_formula_semantics(rev)
    assert sems and sems[0]["operator"] == "multiply"
