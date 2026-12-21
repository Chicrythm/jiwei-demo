# jiwei-demo 数据说明

> 仅用于本地演示与学习。所有数据来源都记录在下方；真实办案前必须以官方最新文本、经审批的业务数据和内部规范为准。

## 1. 党纪法规与制度（公开）

原始 HTML 保存在 `data/raw/regulations/`。来源：

| 文件 | 文本 | 来源 URL |
|---|---|---|
| `01_中国共产党纪律处分条例_2023.html` | 中国共产党纪律处分条例（2023年修订） | https://www.gov.cn/zhengce/202312/content_6922758.htm |
| `02_中华人民共和国监察法.html` | 中华人民共和国监察法 | http://www.npc.gov.cn/c2/c30834/202502/t20250205_442676.html |
| `03_中华人民共和国监察法实施条例.html` | 中华人民共和国监察法实施条例（国家监察委员会公告第2号转载） | https://xianyang.qinfeng.gov.cn/info/1072/69012.htm |
| `04_中国共产党纪律检查机关监督执纪工作规则.html` | 中国共产党纪律检查机关监督执纪工作规则 | https://www.nmgjjjc.gov.cn/single/2023/05/12/23051215110429732732-18050211181392910050.html |
| `05_纪检监察机关处理检举控告工作规则.html` | 纪检监察机关处理检举控告工作规则 | http://zhejiang.12388.gov.cn/pzjg/szjgjgw/m/law-d10.html |
| `06_中华人民共和国公职人员政务处分法.html` | 中华人民共和国公职人员政务处分法 | https://www.spp.gov.cn/spp/fl/202006/t20200620_466985.shtml |
| `07_中国共产党纪律检查委员会工作条例.html` | 中国共产党纪律检查委员会工作条例 | https://www.gov.cn/zhengce/2022-01/04/content_5666380.htm |

说明：

- 以上均为公开发布的党内法规/国家法律文本，从政府或官方媒体网站下载的原始网页快照；没有使用任何未公开材料。
- 网页为转载/专题页面，可能与正式发布版本存在排版差异；解析后的文本需保留文件来源和抓取日期。
- 抓取日期：2026-12-18。

## 2. 政府采购公开数据（公开）

- 文件：`data/raw/procurement/ccgp_data.json`
- 上游仓库：https://github.com/songweilovelj-cyber/culture-procurement-monitor
- 上游许可：MIT（见 `data/raw/procurement/UPSTREAM_LICENSE.txt`）；数据内容来自中国政府采购网（www.ccgp.gov.cn）公开公告，版权归原作者。
- 数据概况：369 条文宣/文旅行业信息化采购项目。上游 JSON 的 `total_count` 字段为 349，与 `projects` 数组 369 条不一致；本演示系统以 `projects` 数组的 369 条为准。上游 `data_range` 标为 2026-01-01 至 2026-06-26，但 `date` 字段实际跨 2025-08-18 至 2026-07-24，也存在口径差异；预算覆盖率约 78.6%，中标单位覆盖率约 19%。本数据集的项目均为信息化采购（`is_it` 全为 true），不代表全部政府采购；适合做统计问数、采购阶段分析，不适合作为“围标串标”定论依据。
- 结构化字段：id、title、url、industry、province、phase、budget、agency、agent、date、isIT、itType、isMinistry、winner。

## 3. 合成业务数据（待生成）

纪委监督执纪涉及的银行流水、惠民惠农补贴、公车使用、举报件等微观数据通常不公开，且真实数据高度敏感。本演示系统使用明确标注为虚构的合成数据：

- 人员、身份证号、手机号、企业名称、银行账号等均为生成值，不对应真实主体；
- 注入可解释的异常模式（重复领取、死亡后继续领取、同卡多人、异常时间/金额、供应商集中等），用于演示 P4 的规则筛查和 P1/P2/P3 的流程；
- 所有页面显著标注“演示数据，非真实案件”。

如后续获得经审批的非敏感真实样本，可按同样 schema 替换；在此之前不要将任何真实举报、案件、个人信息写入本项目。

### 3.1 新表接入模拟数据（合成）

- 文件：`data/raw/synthetic/vehicle_usage.csv`，由 `scripts/generate_vehicle_usage.py` 生成（随机种子固定）。
- 180 条合成公务用车使用记录、12 个字段、8 辆虚构车辆（车牌如“示A·70001”）、2026-09-01 至 2026-11-30、周末记录 45 条。
- 字段：`record_id`、`vehicle_id`、`plate_no`、`use_date`、`start_time`、`end_time`、`purpose`、`destination`、`mileage`、`driver`、`approver`、`is_weekend`。
- 用途：在“数据资产 → 新表接入模拟”中实际执行质检、落库 DuckDB 的 `vehicle_usage` 表、更新数据目录、生成 `data/semantic/extensions/vehicle_usage.yaml` 语义扩展，并做验收查询。
- 该表是**模拟接入**示例，不代表真实公车数据；接入后数据资产目录为 5 项。

## 4. 使用边界

- P1 法规检索问答只能作为“检索/草拟辅助”，引用必须能回到原文条款；不得替代审核与定性量纪。
- P2 智能问数只连接只读 DuckDB 演示库；生成的 SQL 必须展示并校验，不能自动对生产库执行。
- P3 文书生成仅输出草稿模板，必须人工修改、核对事实和条款。
- P4 异常筛查只提供线索提示，不直接认定违纪违法；每条命中保留原始行号/证据字段。

## 5. 语义层与评测数据（方案 B 新增）

- `data/semantic/p2_semantic.yaml`：P2 语义层定义（benefit / procurement 两个 domain 的指标、维度、筛选字段）。
- `data/semantic/extensions/vehicle_usage.yaml`：模拟接入后生成的 vehicle 领域扩展（trip_count、mileage_total_km 等）。
- `data/catalog/datasets.json`：数据资产目录（来源、记录数、敏感等级、质量、字段、用途）。
- `data/processed/activity_log.jsonl`：演示级最近操作记录；不是正式审计。
- `data/processed/jiwei_demo.duckdb` 中的法规内容三表：`regulation_documents`（法规元数据）、`regulation_articles`（法条主记录）、`regulation_change_log`（旧值/新值/原因/操作人/时间）。`regulations.jsonl` 与 `regulations_meta.json` 是由 DuckDB 内容主库重建的物化检索索引，日常维护请在管理台“内容维护”操作，不要直接改 JSONL。
- `data/eval/p2_semantic_eval.jsonl`：40 题内部 P2 聚合问数评测集（问题 + 标准 QueryPlan + 标准 SQL + 行数）。
- `data/eval/p2_semantic_results_*.jsonl`、`p2_semantic_summary_*.json`：3B/0.5B 的原始与规范化后评测结果。
- 评测方法与结果见仓库 `docs/p2-semantic-validation.md`。评测集为项目自建，不构成真实业务基准。

> 语义层和评测集的指标口径与合成数据 schema 绑定；如果重跑 `scripts/generate_synthetic.py` 改变数据，请重新执行 `build_p2_eval.py` 生成标准结果并重新评测。
