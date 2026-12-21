# 数据说明

本目录包含系统运行所需的原始数据、处理产物、数据资产目录、指标口径与评测集。当前工作区由**公开数据**与**系统预置数据**组成，不含真实案件、举报或个人信息。正式上线时应由管理员按审批流程接入经分类分级、脱敏和授权的业务数据。

## 1. 目录结构

| 路径 | 内容 |
|---|---|
| `data/raw/regulations/` | 7 部公开法规网页快照 |
| `data/raw/procurement/ccgp_data.json` | 公开政府采购公告（369 条） |
| `data/raw/builtin/` | 系统预置业务数据：人员、补贴发放、公务用车、线索记录与规则场景文件 |
| `data/processed/regulations.jsonl` | 827 条法规条目，供检索使用 |
| `data/processed/regulations_meta.json` | 法规元数据与快照信息 |
| `data/processed/regulations_fulltext.txt` | 法规全文快照 |
| `data/processed/jiwei.duckdb` | DuckDB 分析库（业务表、法规内容表、视图） |
| `data/processed/data_dictionary.md` | 业务表和数据接入表字段说明 |
| `data/processed/activity_log.jsonl` | 工作台“最近操作”简版日志（不是正式审计） |
| `data/catalog/datasets.json` | 数据资产目录（名称、类型、来源、记录数、级别、质量、字段、用途） |
| `data/semantic/p2_semantic.yaml` | 补贴、采购两个基础领域的指标/维度/筛选口径 |
| `data/semantic/extensions/vehicle_usage.yaml` | 数据接入后生成的公务用车领域口径 |
| `data/eval/` | 40 题数据问答内部评测集与评测结果 |


## 2. 数据来源与当前规模

| 数据集 | 规模 | 来源与说明 |
|---|---|---|
| 公开法规 | 7 部 / 827 条 | 中国政府网、中国人大网、最高人民检察院等公开页面快照；以官方最新文本为准 |
| 公开采购 | 369 条 | 中国政府采购网公开公告聚合数据（文宣/文旅行业信息化采购）；上游 `total_count` 与 `projects` 数组条数有差异，本系统以 `projects` 的 369 条为准；预算约 78.6% 覆盖，中标单位约 19% 覆盖 |
| 人员 | 320 人 | 系统预置数据；姓名、账号、证件号已脱敏 |
| 补贴发放 | 664 笔 | 系统预置数据；覆盖死亡后领取、重复发放、共用账号等核查场景 |
| 公务用车 | 180 条 / 12 字段 / 8 辆车 | 系统预置数据；日期范围 2026-09-01 至 2026-11-30，周末记录 45 条 |
| 线索记录 | 2 条 | 用于文书起草功能验证；不含真实案件信息 |

## 3. 数据构建与刷新

```bash
.venv/bin/python scripts/generate_builtin_data.py       # 系统预置人员/补贴/线索数据
.venv/bin/python scripts/generate_vehicle_usage.py  # 公务用车数据
.venv/bin/python scripts/parse_regulations.py       # 法规 HTML → regulations.jsonl/meta
.venv/bin/python scripts/build_db.py                # 构建 DuckDB 基础业务表与数据字典
.venv/bin/python scripts/init_regulation_db.py      # 初始化/同步法规内容三表与检索索引
```

- `build_db.py` 会重建采购、人员、补贴相关表以及 `data/processed/data_dictionary.md`；如需保留数据接入表和法规内容，应在重建后执行 `init_regulation_db.py`，并通过数据资产页重新接入公务用车数据（或在脚本中补全流程）。
- 法规内容优先通过管理台“内容管理”维护；`init_regulation_db.py` 幂等同步已存在的法规内容与检索索引。
- 数据资产目录与语义层扩展在数据接入时更新；评测数据在 `data/eval/`，重建指标或数据后应重新生成/复测。

## 4. DuckDB 主要表

| 表/视图 | 用途 |
|---|---|
| `procurement_projects` | 公开采购项目 |
| `persons` | 人员信息 |
| `benefit_payments` | 补贴发放记录 |
| `benefit_payment_details` | 发放记录 + 人员信息视图 |
| `vehicle_usage` | 公务用车使用记录 |
| `regulation_documents` | 法规元数据 |
| `regulation_articles` | 法条主记录（软停用、版本递增） |
| `regulation_change_log` | 法规变更记录（旧值/新值/原因/操作人/时间） |
| `regulation_content_updates` | 法条级变更视图；用于“最近新增/修改的法规条文”查询 |
| `data_dictionary` | 表/字段说明（MD 版本的辅助表） |

完整字段以 `data/processed/data_dictionary.md` 和 DuckDB `information_schema.columns` 为准；法规三表与视图的说明由 `scripts/init_regulation_db.py` 自动追加。

## 5. 指标口径与数据问答

- 基础领域：`benefit`（补贴）、`procurement`（采购）；数据接入后新增 `vehicle`（公务用车）。
- 模型只选择已登记的 `metrics` / `dimensions` / `filters`，程序校验并编译 SQL；不直接接受整库 schema 自由生成。
- 常用问题与来源标注在 `app/text2sql.py`；“最近新增/修改的法规条文”以 `regulation_content_updates` 为口径，只统计“内容管理”产生的法条级变更，初始化导入的 827 条不计入新增。
- 更详细的技术设计与安全边界见 `documents/技术方案与架构设计.md`。

## 6. 评测

`data/eval/p2_semantic_eval.jsonl` 为 40 题数据问答内部评测集（20 题补贴 + 20 题采购），结果按结果集全等比较。3B 原始 QueryPlan 37/40（92.5%），程序规范化后 40/40。评测结果文件保留原始与规范化两套结果；该评测为项目内部评测，不代表真实业务场景的泛化能力。

## 7. 数据维护建议

- 正式上线前替换预置数据时，请保留数据来源、批次、时间和责任人记录，并完成分类分级、脱敏、权限审批和审计；
- 公开采购与法规均有覆盖范围/时效边界，正式引用前请核对上游原始数据与官方最新文本；
- 每次数据或指标口径变化后，重新执行数据校验、更新数据字典，并复测数据问答与线索核查结果；
- 不要把真实敏感数据上传至公网模型；模型与数据边界见技术文档第 7、9 节。
