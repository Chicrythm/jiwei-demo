# P2 语义层验证报告（方案 B 门槛）

日期：2026-12-18  
模型：`qwen2.5-coder:3b`（Qwen2.5-Coder-3B-Instruct GGUF Q4_K_M，Ollama 0.40.23 本地运行，`num_ctx=4096`）  
对照：`qwen2.5:0.5b`（本地，491MB）

## 1. 目的

按 grill-me 选定的方案 B，把 P2 从“让模型直接写 SQL”改成“模型只输出受约束的 QueryPlan，程序编译 SQL”。在扩展 P3 前先验证：

> 40 道聚合问数，结果级全等率 ≥ 80%。

## 2. 实现

1. 语义层：`data/semantic/p2_semantic.yaml`，声明两个 domain：
   - `benefit`：7 个指标、3 个维度、3 个筛选字段；
   - `procurement`：5 个指标、5 个维度、5 个筛选字段。
2. 模型 prompt：只允许使用已声明 ID；输出 `metrics / dimensions / filters / sort / limit` 的 JSON；9 条 few-shot 示例；`format=json`。
3. 校验与重试：JSON → 计划校验（ID、重复、排序字段、limit）→ 失败时把错误反馈给模型重试，最多 2 次。
4. 编译前确定性规范化：
   - 已被 filters 等值固定的字段不再作为维度输出；
   - 问题没有明确要求“前N/最高N/排名”时，去掉模型擅自加的 `limit`。
   （规范化只影响冗余列/限制，不新增筛选条件。）
5. 编译：程序按语义层生成 DuckDB SQL；只读连接执行；AST/白名单校验。
6. 路由：明细/记录类问题（如“哪些人去世后仍在领取补贴”）不使用语义层，走已校验示例库，避免把“明细”答成“计数”。

## 3. 评测集

`data/eval/p2_semantic_eval.jsonl`，共 40 题：

- 20 题补贴：按村/项目/月分组、总量/笔数/人数/死亡后领取/平均、项目筛选、村筛选、月份筛选、Top 3；
- 20 题采购：按省/阶段/行业/信息化类型分组、项目数/预算总额/平均/最高、总量、省/阶段/行业/类型筛选、Top 5。

每题有标准 QueryPlan、标准 SQL 与行数；结果比较采用“归一化后的结果集全等”（列名集合一致、行数据一致，忽略行序）。评测脚本：`scripts/eval_p2_semantic.py`。

## 4. 结果

### 3B（原始 QueryPlan）

```
total:      40
passed:     37    exact_rate: 92.5%    gate_80pct: true
benefit:    19/20 (95.0%)
procurement:18/20 (90.0%)
elapsed:    43.2s（另一次 46.1s）
```

3 个失败：

| 题号 | 问题 | 原错误 | 性质 |
|---|---|---|---|
| B19 | 青石镇青山村的补贴发放笔数 | 已用 filter 固定 village，又按 village 分组 | 冗余维度（数值本身正确，多一列） |
| P04 | 各省政府采购项目的最高预算 | 误加 `sort + limit=1` | 把“各省最高预算”当成“最高的1个省” |
| P19 | 文化行业的政府采购项目数量 | filter industry=文化，又按 industry 分组 | 冗余维度（数值本身正确，多一列） |

原始计划与结果：`data/eval/p2_semantic_results_qwen2.5-coder-3b_raw.jsonl` / `..._raw.json`。

### 加入程序规范化后

```
passed: 40/40 = 100%   gate_80pct: true
benefit 20/20, procurement 20/20
```

规范化计划与结果：`data/eval/p2_semantic_results_qwen2.5-coder-3b.jsonl` / `..._summary...json`。

> 注意：规范化只能修复结构性冗余/误加限制，不能把语义错误变成正确。因此报告中同时保留原始 37/40 与规范化 40/40；P04 类“把分组最高误当 Top1”的提示词问题，应在后续用更多少样本或独立评测继续验证。

### 0.5B 对照

0.5B 在相同题集、相同语义层下能完成部分简单计划，但多次运行均明显低于 80% 门槛且输出波动大（典型错误：总量题擅自加维度、filter 被忽略、TopN 乱加 limit），因此不作为 P2 主生成模型。其模型文件仍保留用于对照和降级。

## 5. 结论

- **门槛通过**：3B 原始计划 37/40 = 92.5% ≥ 80%；按约定进入 P3 扩展。
- 生成耗时：约 1 秒/题（缓存后），首次加载约数秒；明显快于 7B 路径。
- 评测局限：
  - 这是内部自建演示集，不是独立公开基准；
  - few-shot 示例与部分题目同领域，可能高估泛化；
  - 只覆盖补贴/采购两个演示 domain 的聚合问数；
  - “规范化后 100%”不代表任意问题可问对，遇到新指标/新维度仍需维护语义层并补评测。

## 6. P3 扩展（门槛通过后的实现）

- 新增 `app/docgen_structured.py`：只生成 `verification_narrative`（核实叙述）和 `handling_suggestion`（处理建议）两个 JSON 字段；要求提供 `fact_ids` 与 `cite_ids`。
- 程序校验：fact ID / cite ID 合法性、定性量纪禁语、数字/日期/金额/计数回链、长度、重复率；失败回退模板。
- 报告其余章节（线索来源、主要证据、法规检索、说明）由程序用线索字段直接组装。
- 2 条合成线索实测均通过结构化生成（其中第 2 条最初因“2026年4月8日”与“2026-04-08”格式差异被误拦，已修正日期规范化后通过）。P3 尚未建立独立的多案例基准，后续应补到 8 例以上并加入盲评。

## 7. 复现

```bash
cd jiwei-demo
# 构建 40 题评测集
.venv/bin/python scripts/build_p2_eval.py
# 3B 评测（使用已导入的 Ollama 模型）
OLLAMA_MODEL=qwen2.5-coder:3b .venv/bin/python scripts/eval_p2_semantic.py
# 0.5B 对照
OLLAMA_MODEL=qwen2.5:0.5b .venv/bin/python scripts/eval_p2_semantic.py
```

依赖：模型 `qwen2.5-coder:3b` 由 `run_demo.sh` 从 `.models/qwen2.5-coder-3b-instruct-q4_k_m.gguf` 自动导入；评测输出写入 `data/eval/`。

## 8. V1.3 新表接入扩展（vehicle）

V1.3 的“数据资产 → 新表接入模拟”会在 DuckDB 生成 `vehicle_usage`（180 条合成公车记录）并写入 `data/semantic/extensions/vehicle_usage.yaml`，追加一个 `vehicle` 领域。

- 扩展领域只在问题包含“车辆 / 公车 / 用车 / 里程 / 车牌 / 驾驶员”等提示时，才加入车辆 few-shot 示例；其他问题继续使用基础两领域 prompt。
- 加入扩展后，基础 40 题评测仍为原始 37/40、规范化 40/40（2026-12-18 复测）。
- 新领域只做了少量语义问数验证（“各车辆的行驶里程合计”“周末用车次数最多的 3 辆车”“各用途的用车次数”），**不在基础 40 题评测范围内**，不能据此宣称新表问数的泛化准确率。
- 该扩展是模拟接入，不替代正式的数据接入审批、脱敏、权限隔离与独立评测。

## 9. V1.5：法规内容查询与领域守卫

- 语义层仍是显式登记的领域集合（benefit / procurement / vehicle）；不会把整库 schema 自动交给模型实时写 SQL。
- 为法规内容新增 DuckDB 视图 `regulation_content_updates`，并在 P2 校验示例库登记 `最近新增的法规条文`、`最近修改的法规条文`（含“最近新增的法规有什么”等别称）。
- 这两个示例只读取管理台维护产生的法条级变更；初始化导入的 827 条不计入新增。新增法条后可以查到；没有变更记录时返回 0 行并提示先到“内容维护”新增。
- 新增领域守卫：含“法规/法条/条文/条例/法律”且不含补贴/采购/车辆等数据词的问题，不再进入语义层；未收录的法规问题会返回明确引导，避免被错误映射为补贴/采购统计。
- 自由 SQL（实验）的 schema prompt 已包含 `regulation_documents`、`regulation_articles`、`regulation_change_log`、`regulation_content_updates`；仍只允许单条只读 SELECT。
- 基础 40 题语义评测不包含法规领域；加入法规内容查询和领域守卫后重新跑 smoke/40 题，保持 37/40（原始）、40/40（规范化）。
