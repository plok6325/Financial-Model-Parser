# Excel Financial Model Semantic Parser  
## 项目交接文档

### 1. 项目目标

本项目目标是构建一个 **AI 原生的 Excel 财务模型理解系统**。

输入为分析师维护的 `.xlsx` 财务模型，例如卖方研究模型、公司预测模型、业务拆分模型等。

系统不只是读取 Excel 中的数字，而是需要理解：

- Workbook 的整体结构
- 各个 Sheet 的用途
- 财务报表区域
- 业务拆分区域
- Operating Drivers
- Assumptions
- Actual / Estimate / Guidance
- Metric 的业务含义
- Formula 的计算关系
- Metric 之间的驱动关系
- Segment 与 Metric 的归属关系
- Revenue / Profit / EPS 等指标如何逐层形成

最终目标是将一个 Excel 文件转换成：

> **Financial Model Semantic Graph / Financial Model IR**

供后续 LLM 查询、分析、情景推演和 Research OS 使用。

---

# 2. 核心设计原则

系统必须明确区分两类信息。

## 2.1 Structural Truth

由 Excel 本身确定，不能由 LLM 猜测。

包括：

- Sheet
- Cell
- Range
- Value
- Formula
- Formula dependency
- Cell style
- Font color
- Fill
- Number format
- Merge
- Hidden rows / columns
- Named Range
- External Link
- Table
- Row / column location

这些信息属于：

> **事实层 / Structural Layer**

任何 Formula Dependency 必须来源于 Excel Parser，而不能来源于 LLM 推测。

---

## 2.2 Semantic Interpretation

由 LLM 根据上下文进行语义判断。

例如：

- `DP391` 是 `Client CPU Units`
- `DP394` 是 `Client CPU ASP`
- `DP387` 是 `Client CPU Revenue`
- `DP391 × DP394 → DP387` 的经济含义是：

```text
Units × ASP → Revenue
```

这些信息属于：

> **语义层 / Semantic Layer**

LLM 可以进行判断，但必须：

- 输出结构化结果
- 给出 confidence
- 支持 unknown
- 不得修改 Structural Truth
- 不得凭空创造 dependency

---

# 3. 总体架构

```text
.xlsx
  │
  ▼
Excel Parser
  │
  ├── Cells
  ├── Values
  ├── Formulas
  ├── Styles
  ├── Layout
  ├── Named Ranges
  └── Formula Dependencies
  │
  ▼
Workbook Structural Graph
  │
  ▼
Region Detection
  │
  ▼
Metric Semantic Extraction
  │
  ▼
Period / Time Semantic Parsing
  │
  ▼
Formula Semantic Interpretation
  │
  ▼
Global Semantic Reconciliation
  │
  ▼
Financial Model IR
  │
  ▼
Financial Semantic Graph
  │
  ├── LLM Query
  ├── Model Explanation
  ├── Dependency Trace
  ├── Scenario Analysis
  └── Research OS
```

---

# 4. 技术栈

整个系统使用 Python 驱动。

第一阶段推荐：

```text
Python 3.12

excel-parser
Pydantic
NetworkX（如 excel-parser 内部 graph 不足再使用）
FastAPI
LLM SDK
```

后续可增加：

```text
DuckDB
Polars
formulas
LibreOffice / Excel calculation engine
```

DuckDB 第一阶段不是核心依赖。

---

# 5. Excel Parser

优先使用：

```text
knowledgestack/excel-parser
```

建议 Fork 到项目内部，避免核心能力依赖第三方未来行为变化。

Excel Parser 的责任：

```text
.xlsx
 ↓
Workbook Graph
```

必须保留：

```text
cell coordinate
value
formula
style
number format
font
fill
merged cells
sheet
range
formula dependency
formula AST
```

Parser 不负责理解：

```text
Revenue
CPU Units
ASP
Gross Margin
EPS
CCG
DCAI
```

这些属于 Semantic Layer。

---

# 6. 数据处理分层

建议严格采用以下层级。

## Level 0：Workbook

识别：

```text
这是哪个公司？
这是哪类模型？
包含哪些 Sheet？
预测时间范围是什么？
```

示例：

```json
{
  "company": "Intel",
  "model_type": "equity_research_financial_model",
  "forecast_start": "3Q26E",
  "forecast_end": "FY29E"
}
```

---

# 7. Level 1：Sheet Semantic

每个 Sheet 首先进行粗粒度分类。

类型建议：

```text
cover
income_statement
balance_sheet
cash_flow
financial_model
segment_model
operating_model
valuation
assumptions
update_notes
raw_data
unknown
```

输出：

```json
{
  "sheet": "worksheet",
  "semantic_type": "operating_model",
  "description": "Detailed segment and operating driver model",
  "confidence": 0.96
}
```

---

# 8. Level 2：Region Detection

不能直接把整个 Sheet 交给 LLM。

需要先切分成语义区域。

Region 可能是：

```text
Income Statement
CCG
DCAI
Client CPU
Server CPU
Gross Margin
Capex
EPS
Valuation
```

Region Detector 可以结合：

- Blank rows
- Merged headers
- Bold / fill
- Row labels
- Formula density
- Column headers
- Repeating time periods
- Dependency density
- LLM

输出：

```json
{
  "sheet": "worksheet",
  "range": "DN380:DV405",
  "region_type": "operating_driver",
  "title": "Client CPU",
  "entity": "CCG",
  "confidence": 0.97
}
```

---

# 9. Level 3：Metric Extraction

这是 Semantic Layer 最重要的一步。

系统需要把：

```text
worksheet!DP391
```

转换成：

```text
Intel
└── CCG
    └── Client CPU Units
```

建议 Metric Schema：

```python
class MetricSemantic(BaseModel):

    metric_id: str

    name: str

    canonical_name: str | None

    metric_type: str

    company: str | None

    business_segment: str | None

    unit: str | None

    source_sheet: str

    source_range: str

    row: int | None

    confidence: float
```

metric_type 建议：

```text
financial_statement
operating_driver
assumption
subtotal
calculated_metric
valuation_metric
share_count
tax_metric
margin
growth_rate
unknown
```

例如：

```json
{
  "metric_id": "intel.ccg.client_cpu.units",
  "name": "Client CPU Units",
  "canonical_name": "CPU Units",
  "metric_type": "operating_driver",
  "company": "Intel",
  "business_segment": "CCG",
  "unit": "million units",
  "source_sheet": "worksheet",
  "source_range": "DP391:DV391",
  "confidence": 0.98
}
```

---

# 10. Level 4：Period / Time Semantic

Excel Column 不能永久以：

```text
DP
DQ
DR
DS
```

存在。

必须转换成 Financial Period。

建议 Schema：

```python
class Period(BaseModel):

    raw_label: str

    fiscal_year: int | None

    fiscal_quarter: int | None

    period_type: str

    status: str
```

例如：

```json
{
  "raw_label": "3Q26E",
  "fiscal_year": 2026,
  "fiscal_quarter": 3,
  "period_type": "quarter",
  "status": "estimate"
}
```

status：

```text
actual
estimate
guidance
consensus
unknown
```

Period Parser 优先使用 Python Rule。

例如 regex：

```text
1Q26
2Q26A
3Q26E
FY27E
2027E
```

LLM 只处理复杂或模糊情况。

---

# 11. Level 5：Formula Semantic Interpretation

Excel Parser 已经负责提供：

```text
DP391 → DP387
DP394 → DP387
```

以及：

```excel
=DP391*DP394/1000
```

Semantic Layer 需要把它解释成：

```text
Client CPU Units
       ×
Client CPU ASP
       ↓
Client CPU Revenue
```

输入给 LLM：

```json
{
  "target": {
    "cell": "worksheet!DP387",
    "metric": "Client CPU Revenue"
  },
  "formula": "=DP391*DP394/1000",
  "inputs": [
    {
      "cell": "worksheet!DP391",
      "metric": "Client CPU Units"
    },
    {
      "cell": "worksheet!DP394",
      "metric": "Client CPU ASP"
    }
  ]
}
```

输出：

```json
{
  "relationship_type": "driver_formula",
  "semantic_formula": "Revenue = Units × ASP",
  "target_metric": "Client CPU Revenue",
  "drivers": [
    "Client CPU Units",
    "Client CPU ASP"
  ],
  "operator": "multiply",
  "confidence": 0.99
}
```

注意：

> LLM 只能解释 dependency，不能创造 dependency。

---

# 12. Financial Model IR

最终不应该让系统长期依赖 Excel Cell。

Cell 是 Source。

Metric 才是 Semantic Entity。

最终建议形成：

```text
FinancialModel
│
├── Company
│
├── Segments
│
├── Metrics
│
├── Periods
│
├── Assumptions
│
└── Relationships
```

例如：

```json
{
  "company": "Intel",

  "metrics": [
    {
      "id": "intel.ccg.client_cpu.units",
      "name": "Client CPU Units"
    },
    {
      "id": "intel.ccg.client_cpu.asp",
      "name": "Client CPU ASP"
    },
    {
      "id": "intel.ccg.client_cpu.revenue",
      "name": "Client CPU Revenue"
    }
  ],

  "relationships": [
    {
      "source": "intel.ccg.client_cpu.units",
      "target": "intel.ccg.client_cpu.revenue",
      "type": "drives"
    },
    {
      "source": "intel.ccg.client_cpu.asp",
      "target": "intel.ccg.client_cpu.revenue",
      "type": "drives"
    }
  ]
}
```

---

# 13. Semantic Graph

Graph Node 第一阶段只做：

```text
Company
Segment
Metric
Period
```

后续可以增加：

```text
Assumption
Guidance
Valuation
Scenario
Event
```

Graph Edge 第一阶段：

```text
belongs_to
drives
calculated_from
aggregates_into
reported_as
estimated_for
```

最终形成：

```text
Intel
│
├── CCG
│   │
│   ├── Client CPU Units
│   │
│   ├── Client CPU ASP
│   │
│   └── Client CPU Revenue
│   │
│   └── CCG Revenue
│
├── DCAI
│
├── Revenue
│   │
│   └── Gross Profit
│       │
│       └── Operating Income
│           │
│           └── EPS
```

---

# 14. LLM 职责

LLM 只负责模糊语义问题。

例如：

```text
这个区域是什么？
这个 row 是什么 metric？
这个 metric 属于哪个 segment？
这个公式的经济含义是什么？
这些不同名称是否属于同一个 canonical metric？
```

LLM 不负责：

```text
解析 Cell
读取公式
判断 Formula Dependency
计算 Cell Location
识别数值
构建真实 formula edge
```

这些必须使用确定性 Python Logic。

---

# 15. LLM Prompt 基础约束

System Prompt 建议：

```text
You are parsing a sell-side equity research financial model.

Your task is to convert spreadsheet structure into a normalized
financial semantic representation.

Do not produce investment conclusions.

You must distinguish:

1. financial statement metrics
2. operating drivers
3. assumptions
4. calculated metrics
5. subtotals
6. business segments
7. historical actuals
8. analyst estimates
9. company guidance
10. valuation outputs

Formula dependencies provided by the system are authoritative.

Never invent dependencies.

Use row labels, column headers, units, formulas, styles,
nearby context and dependency relationships to infer semantics.

Return unknown when evidence is insufficient.

Always provide confidence.
```

所有 Semantic Task 强制 Structured Output。

禁止自由文本作为系统内部数据。

---

# 16. Global Reconciliation

局部识别完成后，必须进行一次全局校正。

原因：

不同 Region 可能存在：

```text
Revenue
Total Revenue
Intel Revenue
Company Revenue
```

这些名字可能指向同一个 Metric。

也可能存在：

```text
Revenue
CCG Revenue
Client CPU Revenue
```

名字相似但不是同一个 Metric。

Global Reconciliation 负责：

```text
canonicalization
entity resolution
deduplication
hierarchy reconstruction
cross-region consistency
```

最后生成稳定 ID：

```text
intel.revenue

intel.ccg.revenue

intel.ccg.client_cpu.revenue

intel.ccg.client_cpu.units

intel.ccg.client_cpu.asp
```

---

# 17. Source Provenance

所有 Semantic Entity 必须能追溯到 Excel。

例如：

```json
{
  "metric_id": "intel.ccg.client_cpu.units",

  "source": {
    "workbook": "intel_model.xlsx",
    "sheet": "worksheet",
    "range": "DP391:DV391"
  }
}
```

Relationship 也必须保存来源：

```json
{
  "source_metric": "intel.ccg.client_cpu.units",
  "target_metric": "intel.ccg.client_cpu.revenue",

  "relationship": "drives",

  "structural_source": {
    "type": "excel_formula",
    "formula": "=DP391*DP394/1000"
  },

  "semantic_source": {
    "type": "llm",
    "confidence": 0.99
  }
}
```

这是整个系统可审计性的核心。

---

# 18. 第一阶段不要做的事情

第一阶段禁止扩散范围。

暂时不要：

```text
建立大型知识图谱数据库
向量数据库
复杂 RAG
自动修改 Excel
自动重算整个 Excel
Scenario Engine
Agent 多智能体
Research OS 全面整合
复杂 UI
```

第一阶段唯一目标：

> 把一个真实卖方 Excel 财务模型可靠地转换成 Semantic Model。

---

# 19. MVP 四个 Semantic Task

第一阶段只实现以下四个 LLM Task。

## Task 1：Region Classification

输入：

```text
Excel Region
```

输出：

```text
financial statement
operating model
driver
assumption
valuation
notes
unknown
```

---

## Task 2：Metric Extraction

输入：

```text
row label
header
unit
formula
style
nearby rows
region context
```

输出：

```text
MetricSemantic
```

---

## Task 3：Formula Semantic Interpretation

输入：

```text
target metric
source metrics
formula
```

输出：

```text
Units × ASP → Revenue
Revenue × Margin → Gross Profit
Segment Revenue SUM → Total Revenue
```

---

## Task 4：Global Model Summary

只能读取已经形成的 Semantic Graph。

回答：

```text
这个模型如何预测 Revenue？

这个模型如何预测 EPS？

主要 Operating Drivers 是什么？

有哪些关键 Assumptions？

模型预测路径是什么？
```

---

# 20. MVP 验收问题

使用真实 Intel 财务模型作为测试样本。

系统至少必须正确回答：

### 问题 1

```text
这个模型主要预测什么？
```

---

### 问题 2

```text
Intel Revenue 是怎么预测出来的？
```

系统必须能够沿 Semantic Graph 给出业务拆分。

---

### 问题 3

```text
EPS 的主要驱动是什么？
```

系统必须沿 dependency chain 找到：

```text
Revenue
Gross Margin
Opex
Tax
Shares
...
```

---

### 问题 4

```text
FY27E 相比 FY26E，
模型里最大的假设变化是什么？
```

要求系统能够：

```text
找到 estimate metrics
比较 period
识别变化
理解 metric semantics
```

---

### 问题 5

```text
如果 Client CPU ASP 变化，
模型中会影响哪些指标？
```

必须基于真实 Formula Dependency 返回 downstream chain。

不能使用 LLM 猜测。

---

# 21. 验收标准

MVP 成功标准不是：

```text
Excel 能读取
```

也不是：

```text
LLM 能回答一些问题
```

而是：

### Structural Accuracy

Formula Dependency 基本准确。

### Semantic Accuracy

核心 Metric 识别正确。

### Hierarchy Accuracy

能够正确识别：

```text
Company
→ Segment
→ Product
→ Metric
```

### Financial Logic Accuracy

能够识别：

```text
Units × ASP → Revenue

Revenue × Margin → Profit

Segment Sum → Company Revenue
```

### Provenance

所有结论可以回到：

```text
Sheet
Range
Formula
```

### Explainability

系统可以说明：

```text
为什么认为这个 Metric 是 Client CPU Units？
```

而不是黑盒输出。

---

# 22. 推荐项目目录

```text
financial_model_parser/
│
├── app/
│
│   ├── api.py
│
│   └── config.py
│
├── parser/
│
│   ├── workbook_loader.py
│   ├── excel_parser_adapter.py
│   └── structural_graph.py
│
├── semantic/
│
│   ├── region_detector.py
│   ├── sheet_classifier.py
│   ├── metric_extractor.py
│   ├── period_parser.py
│   ├── formula_interpreter.py
│   └── global_reconciler.py
│
├── models/
│
│   ├── workbook.py
│   ├── region.py
│   ├── metric.py
│   ├── period.py
│   ├── relationship.py
│   └── financial_model_ir.py
│
├── graph/
│
│   ├── dependency_graph.py
│   ├── semantic_graph.py
│   └── traversal.py
│
├── llm/
│
│   ├── client.py
│   ├── prompts.py
│   └── schemas.py
│
├── query/
│
│   ├── model_query.py
│   └── llm_tools.py
│
├── tests/
│
│   ├── test_period_parser.py
│   ├── test_metric_extractor.py
│   ├── test_dependency.py
│   └── fixtures/
│
└── main.py
```

---

# 23. 推荐 API / Tool Interface

未来 LLM 不直接读取 Excel。

LLM 使用以下 Tool：

```python
get_workbook_summary()

get_sheet_summary(sheet)

get_region(region_id)

search_metric(query)

get_metric(metric_id)

get_metric_series(metric_id)

get_upstream_drivers(
    metric_id,
    depth=3
)

get_downstream_impacts(
    metric_id,
    depth=3
)

trace_dependency(
    source_metric,
    target_metric
)

get_formula_semantics(metric_id)
```

例如：

```text
User：

为什么 FY27 EPS 增长？
```

Agent：

```text
search_metric("EPS")

↓

get_metric_series("intel.eps")

↓

get_upstream_drivers("intel.eps")

↓

比较 FY26 / FY27 drivers

↓

继续追踪变化最大的 driver

↓

生成回答
```

---

# 24. 不采用普通 RAG 作为核心架构

不要：

```text
Excel
↓
Markdown
↓
Chunk
↓
Embedding
↓
Vector DB
↓
LLM
```

因为会损失：

```text
Formula dependency
Metric hierarchy
Period semantics
Business relationship
Financial causality
```

正确路径是：

```text
Excel
↓
Structural Parsing
↓
Semantic Extraction
↓
Ontology / Graph
↓
Semantic Retrieval
↓
LLM Reasoning
```

Embedding 以后可以用于：

```text
Metric Search
Region Search
Synonym Matching
```

但只能是辅助能力。

---

# 25. 第一阶段开发顺序

建议严格按照以下顺序开发。

### P0

完成 Excel Parser Adapter。

输出：

```text
Workbook
Sheet
Cell
Formula
Dependency
Style
```

### P1

实现 Period Parser。

尽量使用纯 Python Rule。

### P2

实现 Region Detection。

### P3

实现 Metric Extraction。

接入 LLM Structured Output。

### P4

实现 Formula Semantic Interpreter。

### P5

生成 Financial Model IR。

### P6

生成 Semantic Graph。

### P7

实现：

```text
upstream
downstream
trace
search metric
```

### P8

用 Intel Model 完成五个 MVP 问题验收。

---

# 26. 项目的核心边界

必须始终记住：

> Excel Parser 负责告诉系统“模型实际上怎么连”。

> Semantic Layer 负责告诉系统“这些东西在金融意义上是什么”。

> LLM 负责语义判断，不负责定义事实。

最终目标不是做：

> Excel Chatbot

而是做：

> **Financial Model Compiler**

即：

```text
Excel Financial Model
        ↓
      Parse
        ↓
Structural Representation
        ↓
Semantic Compilation
        ↓
Financial Model IR
        ↓
AI Reasoning
```

Excel 是一种原始表达语言。

Financial Model IR 才是后续 AI 真正应该理解和操作的对象。