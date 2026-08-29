# Financial Model Semantic Parser

AI-native Excel financial model understanding system: turns a sell-side `.xlsx`
model into a **Financial Model IR** and **Semantic Graph** that LLMs can query,
explain, and reason over — without ever letting the LLM touch the spreadsheet.

> Excel 是一种原始表达语言。Financial Model IR 才是后续 AI 真正应该理解和操作的对象。

## Core principle

The system strictly separates two layers (design doc §2):

| Layer | Source | Examples |
|---|---|---|
| **Structural Truth** | Excel Parser (deterministic, never LLM) | cells, values, formulas, dependency edges, styles, merges, named ranges |
| **Semantic Interpretation** | LLM (structured output + confidence, or rule fallback) | what is a metric, which segment, what `Units × ASP → Revenue` means |

The LLM may **interpret** dependencies; it may never **invent** them.

## Architecture

```
.xlsx
 └─ parser/excel_parser_adapter.py     ← knowledgestack/excel-parser (pinned SHA)
     └─ StructuralWorkbook + StructuralGraph   (P0)
 └─ semantic/period_parser.py          ← pure regex rules               (P1)
 └─ semantic/region_detector.py        ← region banding + classification (P2)
 └─ semantic/metric_extractor.py       ← LLM structured output w/ rules  (P3)
 └─ semantic/formula_interpreter.py    ← Units × ASP → Revenue           (P4)
 └─ semantic/global_reconciler.py      ← canonical ids, dedupe           (P5)
     └─ FinancialModelIR
 └─ graph/semantic_graph.py            ← Company/Segment/Metric graph    (P6)
 └─ query/model_query.py               ← tool interface + MVP Q&A        (P7)
```

Pipeline order follows design doc §25 (P0–P7). P8 (real Intel model acceptance)
runs the same five questions via `main.py query`.

## Install

```bash
pip install -e ".[dev]"
pytest            # 18 tests: structural accuracy, period rules, MVP questions
```

Requires Python 3.10+. The structural engine
[`knowledgestack/excel-parser`](https://github.com/knowledgestack/excel-parser)
(MIT) is installed from git **pinned to a known-good commit** so third-party
drift can never change Structural Truth. To internalize it, fork the repo and
point the `excel-parser` URL in `pyproject.toml` at the fork — the adapter
(`parser/excel_parser_adapter.py`) isolates all engine API calls.

## LLM configuration (optional)

The pipeline runs fully offline with the deterministic rule engine. For LLM
semantic extraction (MVP Tasks 1–4, structured output only):

```bash
export FM_LLM_API_KEY=sk-...
export FM_LLM_BASE_URL=https://api.openai.com/v1   # any OpenAI-compatible API
export FM_LLM_MODEL=gpt-4o-mini
```

## Usage

```bash
# Parse a workbook -> out/financial_model_ir.json + out/semantic_graph.json
python main.py parse intel_model.xlsx

# Ask MVP acceptance questions (rule engine, Chinese or English)
python main.py query intel_model.xlsx "Intel Revenue 是怎么预测出来的?"
python main.py query intel_model.xlsx "EPS 的主要驱动是什么?"
python main.py query intel_model.xlsx "如果 Client CPU ASP 变化会影响哪些指标?"
python main.py query intel_model.xlsx "FY27E 相比 FY26E 最大的假设变化是什么?"

# Serve the tool interface (doc §23) as HTTP JSON tools
python main.py serve intel_model.xlsx --port 8000
#   GET /tools, /tools/{name}?args={...}, /workbook, /ask?q=...
```

Tool interface available to agents:

```text
get_workbook_summary  get_sheet_summary  get_region  search_metric
get_metric  get_metric_series  get_upstream_drivers  get_downstream_impacts
trace_dependency  get_formula_semantics
```

## Example output

```
Units × ASP chain (every edge carries the excel formula as provenance):

Client CPU Units ─┐
                  ├─(multiply)→ Client CPU Revenue ─┐
Client CPU ASP  ─┘                                  ├─(add)→ Total Revenue
DCAI Revenue ──────────────────────────────────────┘            │
                                              Gross Margin % ──┤(multiply)
                                                               ▼
                                                         Gross Profit ──(÷ shares)→ EPS
```

## Roadmap

- [x] P0–P7 pipeline (this repo)
- [ ] P8 acceptance on a real Intel sell-side model
- [ ] Formula recompute via LibreOffice/Excel engine (formula values)
- [ ] Embedding-assisted metric search (auxiliary only, per doc §24)
- [ ] DuckDB persistence of IR series; FastAPI hardening

## Repository

Remote: `git@github.com:plok6325/Financial-Model-Parser.git`
