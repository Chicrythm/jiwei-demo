# 纪检监察数据智能辅助管理台（P1–P4 本地演示版）

一个**本地可运行、可演示、可追溯、以中文为主**的管理台演示版，演示大模型如何辅助纪检监察日常的四个业务环节，并把数据资产、模型服务和操作指引放入同一个产品化工作区。

## 产品化重构（V1.3 → V1.5）

- **中文为主**：页面标题、导航、品牌、按钮和说明文案统一为中文，不提供多语言切换；SQL、QueryPlan、DuckDB、Ollama 等技术术语保留原词。
- **工作台**：从“总览”升级为任务型工作台，包含 5 个 KPI、4 个快捷入口、最近操作、系统状态和推荐流程。
- **数据资产**：查看数据目录、字段、质量与血缘；提供可重复的“新表接入模拟”（CSV → 质检 → DuckDB → 数据目录 → 语义扩展 → 验收）。
- **模型与接口**：集中展示本地 Ollama、DeepSeek API、离线兜底状态、语义问数数据流与内网部署清单。
- **使用指南**：页面内可下载 Word/PDF 使用说明书，并提供快速开始与常见问题。
- **内容维护（V1.4）**：DuckDB 法规内容主库 + 在线新增/修改/停用法条 + 变更记录与回滚；保存后自动重建 BM25，P1/P3 立即生效。详见 [`docs/content-maintenance.md`](docs/content-maintenance.md)。
- **语义问数规则（V1.5）**：新增“最近新增/修改的法规条文”受控示例、领域守卫与法规内容视图；明确默认语义层不是自动 schema 映射。

| 编号 | 模块 | 演示内容 |
|---|---|---|
| P1 | 法规检索问答 | 7 部公开法规、827 条逐条索引；回答用 `[编号]` 指向检索原文 |
| P2 | 语义问数（QueryPlan → SQL） | 3B 模型只输出语义层 QueryPlan；程序编译受限 SQL、只读 DuckDB 执行；示例回退、表格/图表、来源标注 |
| P3 | 文书辅助起草 | 结构化生成核实叙述与处理建议，事实 id / 引用 id 绑定校验；模板回退、文书校核、Word 导出 |
| P4 | 线索筛查摘要 | 对合成的惠民补贴数据运行 3 条可解释规则，输出命中证据表、统计与 AI 核查提示 |

> 所有业务数据均为**程序生成的合成数据**；法规与采购数据来自公开渠道。演示结果只作线索/草稿辅助，**不能替代人工调查、审核和定性量纪**。

## 快速启动

环境：macOS（已在本机 M1 Pro / 16GB 验证）、Python 3.11、约 4GB 磁盘余量（含 Ollama 运行时与 3B/0.5B 模型）。Linux 内网部署需按第 10 章清单另行验证；`run_demo.sh` 已支持用 `PYTHON_BIN` 指定 Python，并可通过 `HOST=0.0.0.0` 临时开放局域网访问。

```bash
cd jiwei-demo
./run_demo.sh
# 浏览器打开 http://127.0.0.1:8501
```

首次运行会自动：

1. 创建 `.venv` 并安装依赖（若已存在则跳过）；
2. 生成合成数据、解析法规、构建 DuckDB；
3. 使用项目内置的 Ollama 运行时启动本地模型服务；
4. 启动 Streamlit。

**当前配置**：默认本地模型 `qwen2.5-coder:3b`（GGUF，约 2.1GB），用于 P2 语义层 / P1 回答 / P3 结构化起草 / P4 摘要；另有 `qwen2.5:0.5b`（491MB）作为极速对照与降级选择。想要更好的生成效果，可任选其一：

- **本地升级**：把 `.env` 中 `OLLAMA_MODEL` 改为 `qwen2.5:7b`，然后执行
  ```bash
  OLLAMA_MODELS="$PWD/.ollama/models" .ollama/0.40.23/libexec/ollama pull qwen2.5:7b
  ```
  需额外约 4.7GB 下载，16GB 内存可运行但速度一般。
- **云端 API**：本机 `.env` 已配置 `DEEPSEEK_API_KEY`（密钥不入库、不显示）；在左侧“模型服务”切到“DeepSeek API”即可使用；**只用于公开/合成数据演示**。
- **降级到 0.5B**：把 `.env` 中 `OLLAMA_MODEL` 改回 `qwen2.5:0.5b`（项目已有 GGUF，无需网络）；P2 默认改用校验示例库。
- **离线规则**：界面左侧选择“离线规则”，完全不调用大模型，P1 显示检索原文、P2 走已校验示例 SQL、P3 走模板、P4 走规则模板。

> 本机 2026-12-18 演示时，Ollama 以项目内置二进制运行，模型文件保存在 `.models/`，模型数据保存在 `.ollama/models/`。这些大文件已加入 `.gitignore`，不会进入代码仓库。

**界面主题**：全站已改为蓝白高对比金融风配色，并在 `.streamlit/config.toml` 中强制 `base = "light"`，修复了深色环境/局部颜色覆盖导致的文字不清问题。主题色 `#005BAC`，主文字 `#102A43`，背景 `#F3F7FC`。页面截图见 [`docs/images/`](docs/images/)。

**DeepSeek API**：本机 `.env` 已配置 DeepSeek API（密钥不写入代码、文档和截图；`.env` 已被 `.gitignore` 排除且权限 600）。默认仍保持“自动（本地优先）”；在左侧“模型服务”选择“DeepSeek API”即可切换。如密钥曾在聊天、工单等渠道明文出现，建议演示后尽快轮换。

**使用说明书**：[系统使用指南.docx](docs/系统使用指南.docx)　|　[系统使用指南.pdf](docs/系统使用指南.pdf)（V1.5，共 44 页，含界面截图、P1–P4 操作、数据资产与新表接入、模型与内网部署、法规内容维护、故障排查、安全与维护说明）。生成脚本：[scripts/build_user_guide.py](scripts/build_user_guide.py)。

## 数据

详见 [`data/README.md`](data/README.md)。

- 公开法规 7 部（逐条 827 条）：纪律处分条例、监察法、监察法实施条例、监督执纪工作规则、处理检举控告工作规则、政务处分法、纪委工作条例。
- 公开政府采购数据 369 条（文宣文旅行业信息化采购；上游 MIT 许可的公开聚合 JSON）。
- 合成监督业务数据：320 名虚构人员、664 笔补贴发放记录；注入 8 例死亡后领取、6 组重复发放、4 个异常共用账号，另有 1 个演示用“疑似家庭成员共用账号”用于展示误报可能。
- 新表接入模拟数据：`vehicle_usage.csv`（180 条合成公务用车记录、12 个字段、8 辆车、2026-09-01 至 2026-11-30、周末记录 45 条），用于演示 CSV → 质检 → DuckDB → 数据目录 → 语义扩展 → 验收。

数据文件：

```
data/raw/regulations/      # 7 个公开法规 HTML 快照
data/raw/procurement/      # ccgp_data.json + 上游 LICENSE
data/raw/synthetic/        # persons.csv / benefit_payments.csv / injected_patterns.json / sample_clues.json / vehicle_usage.csv
data/catalog/datasets.json # 数据资产目录：来源、记录数、敏感等级、质量、字段、用途
data/processed/            # regulations.jsonl / regulations_meta.json / jiwei_demo.duckdb / data_dictionary.md / activity_log.jsonl
data/semantic/extensions/  # 模拟接入后生成的 vehicle_usage.yaml
```

## 法规内容维护（V1.4）

“内容维护”页把法规维护从“改 JSONL 文件”升级为产品化运营流程：

- DuckDB 新增三张表：`regulation_documents`、`regulation_articles`、`regulation_change_log`；
- 支持在线**新增法规、新增法条、修改法条、停用/恢复法条、查看变更记录、回滚**；
- 保存时填写变更说明与操作人并确认，写入成功即重建 `regulations.jsonl`、`regulations_meta.json` 与 BM25 索引，**P1/P3 不需要重启就能检索到新内容**；
- 旧值/新值/原因/操作人/时间保留在 `regulation_change_log`，可对已有旧版本的回滚；
- 其他资产（采购、合成、语义层、评测集、新表）按“批量导入/版本化 + 评测联动”维护，完整矩阵见 [`docs/content-maintenance.md`](docs/content-maintenance.md)。

> DuckDB 在本机低并发演示中作为内容主库；正式多用户内容运营建议把写入与审批放到 PostgreSQL/SQLite 等事务库，DuckDB 作为只读分析/索引副本。当前没有 SSO/RBAC、审批流和生效日期调度。

## 数据资产与新表接入模拟

数据资产页（左侧“数据资产”）展示 5 项资产（基础 4 项 + 模拟接入 1 项），提供字段、质量、来源和数据血缘。点击“新表接入模拟”中的“执行模拟接入”，系统会真实执行：

1. 读取 `data/raw/synthetic/vehicle_usage.csv` 并做字段/空值/主键/日期/里程质检；
2. 写入本地 DuckDB 的 `vehicle_usage` 表；
3. 更新 `data/catalog/datasets.json`；
4. 生成 `data/semantic/extensions/vehicle_usage.yaml`（vehicle 领域：trip_count / mileage_total_km / avg_mileage_km / weekend_trip_count 等）；
5. 执行验收查询并可在“语义问数”中问“各车辆的行驶里程合计”。

模拟结果：180 条全部通过质检；按用途统计为调研用车 57 次 / 4105.8 公里、公务出行 32 次 / 2290.4 公里、会议保障 31 次 / 1992.4 公里、应急用车 30 次 / 2222.5 公里、其他 30 次 / 2183.5 公里。基础 40 题 P2 评测在加入扩展后仍为原始 37/40、规范化 40/40；扩展领域仅在问题含车辆/公车/用车/里程等提示时启用专用示例。

> 这是**接入模拟**，不是完整数据治理平台；生产接入需走第 9 章的 7 步流程（确权、分类分级审批、只读接入、质检字典、只读表/视图与权限、语义映射与评测、发布运维）。真实数据、敏感字段和权限控制不进入模型上下文。

## 技术选型

| 层 | 选型 | 说明 |
|---|---|---|
| 界面 | Streamlit | 单页多模块管理台：工作台、P1–P4、数据资产、模型与接口、使用指南、系统说明；中文为主 |
| 分析库 | DuckDB | 本地单文件、聚合快、SQL 演示友好；P2 用只读连接 + SQL 校验 |
| 数据接入 | CSV → 质检 → DuckDB → 数据目录 → 语义扩展 | 新表接入有可重复模拟（vehicle_usage）；正式接入需审批、脱敏、只读权限与审计 |
| 法规内容维护 | DuckDB 内容主库 + 版本记录 + BM25 重建 | 在线新增法规/法条、修改、停用、回滚；P1/P3 保存后立即生效；详见 `docs/content-maintenance.md` |
| 法规检索 | JSONL + BM25（jieba 分词） | 无向量库依赖、离线可用、每条都可定位和引用；后续可加向量召回 + rerank |
| P2 语义层 | YAML 指标/维度/筛选 + QueryPlan JSON + 程序编译 SQL | 模型不直接写 SQL；指标和口径受控；40 题内部评测门槛通过 |
| P3 结构化 | 分字段 JSON + fact_id/cite_id 校验 | 模型只生成叙述；事实、引用由程序绑定校验；失败回退模板 |
| 大模型 | 本地 Ollama 优先（默认 Qwen2.5-Coder-3B）；DeepSeek API 可选；离线兜底 | 同一 `LLMClient` 切换三种 provider；模型不可用也不影响演示主流程 |
| 规则 | DuckDB SQL + pandas | 规则透明、可复核；每条命中可回到 `payment_id` 和原始记录 |
| 文书导出 | Markdown / python-docx | 草稿可复制、可下载 Word |

### 为什么不用向量数据库 / Dify 等平台？

首版追求**最小、透明、可离线**：BM25 已足以在 827 条逐条文本上检索出准确条款（`党员违纪的处分种类 → 纪律处分条例第八条`），并避免引入 Embedding 模型、向量库、Docker 编排等额外依赖。后续在“真实业务 + 大法规库”场景可替换为混合检索（BM25 + 向量）和 rerank，但数据权限、引用溯源和人工复核的设计不应改变。

## P2 语义层验证（已通过门槛）

为落实 grill-me 选定的方案 B，P2 从“模型自由写 SQL”改为以下流水线：

```
中文问题 → 3B 模型输出 QueryPlan JSON → 指标/维度/筛选校验 → 程序编译 DuckDB SQL
        → 只读连接执行 → 结果全等评测；失败则回退校验示例库 / 模板
```

- 语义层定义：[`data/semantic/p2_semantic.yaml`](data/semantic/p2_semantic.yaml)。
- 评测集：40 题内部聚合问数（20 题补贴 + 20 题采购），标准 QueryPlan 与标准 SQL 见 [`data/eval/p2_semantic_eval.jsonl`](data/eval/p2_semantic_eval.jsonl)。
- **3B 原始 QueryPlan 结果级全等率：37/40 = 92.5%，通过 ≥80% 门槛**；3 个失败均为“冗余维度”或“擅自加 limit”。加入编译前的确定性规范化（去掉与等值 filters 重复的维度、去掉未要求的前 N 限制）后，**本评测集 40/40**。
- 对照：0.5B 在同一评测集上的多次运行明显低于门槛且输出波动大，因此不把 0.5B 作为 P2 主生成模型。
- **声明**：40 题是项目内部自建的演示评测，不是独立公开基准，也不代表真实案件场景的泛化能力。原始计划与规范化后结果分别保存在 `data/eval/`。详见 [P2 语义层验证](docs/p2-semantic-validation.md)。

### 智能问数如何拿到数据？

数据已经预置在本地 DuckDB 中，**不是模型实时生成的**。默认路径里，3B 模型只读取问题、语义层指标/维度和少量示例，输出 QueryPlan JSON；程序校验并编译 SQL 后，在只读 DuckDB 连接中执行，把结果返回界面。模型不直接连接数据库、不接收整表数据，查询结果也不会回传给模型。“校验示例库”直接执行人工校验 SQL；“自由 SQL（实验）”由模型写单条 SELECT，经 AST/只读校验后执行，同样不生成数据。接入新表（如 `vehicle_usage`）时，需要先落库、登记数据目录和语义映射，模型才能看到该领域的定义。详见说明书 6.9、第 9 章。

### P2 语义问数规则（V1.5）

- **不是自动把整个 DuckDB schema 交给模型实时写 SQL**。默认语义层是显式登记的：当前只覆盖 `benefit`（合成补贴）、`procurement`（公开采购）、`vehicle`（模拟接入的公车表，接入后才启用）；每个领域只允许已声明的指标/维度/筛选，QueryPlan 由程序校验并编译 SQL。
- **语义层只支持聚合/分组问数**。明细/名单/记录/条文类问题优先匹配“校验示例库”；示例库未收录时，自动模式会尝试自由 SQL（实验），仍受只读 + AST 校验。
- **领域守卫**：法规内容问题不会强行套用补贴/采购/公车语义指标。`最近新增的法规条文`、`最近修改的法规条文`（含常见别称“最近新增的法规有什么”）已作为受控示例；数据来自 DuckDB `regulation_content_updates` 视图，仅统计“内容维护”中产生的法条级变更，**初始化导入的 827 条不计入新增**。没有新增/修改记录时会返回 0 行并提示先去“内容维护”。
- **其他法规问题**：全文检索用“法规检索”，新增/修订/停用/回滚用“内容维护”；更自由的法规/内容分析可切“自由 SQL（实验）”，SQL 骨架已经包含 `regulation_documents`、`regulation_articles`、`regulation_change_log`、`regulation_content_updates`。
- **新增表/指标**：数据落库后，仍需登记数据目录、语义层指标口径并通过评测，才会进入默认语义问数；自由 SQL 是实验入口，不是默认主路径。

## 部署

### 当前（本机演示）

见上方“快速启动”。Streamlit 默认只监听 `127.0.0.1:8501`，不对外暴露；页面不连接任何真实纪检业务系统。

### 内网 / 生产化路线（需要另行实施）

1. 数据分类分级、确定允许接入的最小数据集；涉密/未公开案件材料严格隔离；
2. 服务端部署在经批准的 Linux 环境（Python 3.11 + DuckDB，可加 Nginx/SSO），模型用内网 Ollama/vLLM，**不调用公网 API**；
3. 访问控制：用户/角色权限、只读账号、操作日志、导出审批、数据留存策略；
4. 评估与审计：建评测集、记录模型版本/SQL/回答，定期抽检；
5. 将规则引擎接入业务数据前，先在影子模式运行，只出线索、不自动处置。

> 完整的内网部署清单见说明书第 10.5 节：**Ollama 只是模型运行时**，还要补齐离线依赖、Linux 版 Ollama/模型版本、数据接入与脱敏、应用反代/SSO、权限审计、评测合规和运维。当前代码还没有实现正式 SSO/RBAC 和生产审计。

## 使用演示

详细讲解脚本见 [`docs/demo_script.md`](docs/demo_script.md)，内容维护设计见 [`docs/content-maintenance.md`](docs/content-maintenance.md)，四子代理 `grill-me` 给出的下一步可选项见 [`docs/next-step-options.md`](docs/next-step-options.md)。建议 8–12 分钟：

1. **工作台**：数据、模型服务、最近操作和四个模块的关系；
2. **P1**：问“党员违纪的处分种类有哪些？”→ 回答与 `[1]` 原文；
3. **P2**：先问“各村领取补贴的人数”→ 查看 QueryPlan 与程序编译 SQL；再问“哪些人去世后仍在领取补贴”→ 明细类问题自动走校验示例；查看 40 题评测结果；
4. **P3**：选择第一条合成线索 → 结构化生成报告草稿 → 查看事实/引用绑定、校核与 Word 下载；
5. **P4**：展示 3 类规则命中、自检和 AI 核查提示；
6. **数据资产**：查看目录，执行“新表接入模拟”，验收“各车辆的行驶里程合计”；
7. **内容维护**：展示新增/修改法条、版本记录与回滚；修改保存后立即回到 P1 验证；
8. **模型与接口 / 使用指南 / 系统说明**：内网部署、说明书下载、技术选型与边界。

## 项目结构

```
jiwei-demo/
├── streamlit_app.py          # 统一管理台入口（工作台 + P1–P4 + 数据资产 + 模型与接口 + 使用指南 + 系统说明）
├── app/
│   ├── llm.py                # Ollama / DeepSeek / offline provider
│   ├── rag.py                # P1 法规索引与带引用回答
│   ├── semantic.py           # P2 语义层、QueryPlan 校验、程序编译 SQL
│   ├── p2_service.py         # P2 路由：语义层 → 示例库 → 自由 SQL
│   ├── text2sql.py           # P2 示例库、SQL 校验、自由 SQL 兜底
│   ├── docgen.py             # P3 模板草稿、校核、docx 导出
│   ├── docgen_structured.py  # P3 结构化生成、事实/引用绑定校验
│   ├── anomaly.py            # P4 规则筛查、自检、AI/模板摘要
│   ├── activity.py           # 演示级最近操作记录
│   ├── catalog.py            # 数据资产目录读写
│   ├── ingest.py             # 新表接入模拟：质检、落库、目录、语义扩展、验收
│   └── regulation_admin.py   # 法规内容维护：DuckDB 主库、版本记录、索引重建、回滚
├── scripts/
│   ├── generate_synthetic.py # 生成合成数据并注入已知模式
│   ├── parse_regulations.py  # HTML → 逐条 JSONL
│   ├── build_db.py           # 构建 DuckDB 表/视图/数据字典
│   ├── build_p2_eval.py      # 生成 40 题 P2 语义层评测集
│   ├── eval_p2_semantic.py   # P2 结果级全等评测
│   ├── generate_vehicle_usage.py # 生成新表接入模拟 CSV
│   ├── init_regulation_db.py # 初始化/同步法规内容主库与检索索引
│   ├── build_user_guide.py   # 生成使用说明书 DOCX
│   └── smoke_test.py         # 离线端到端自检
├── data/                     # 公开/合成数据、数据目录、语义层与扩展、评测集与结果（含法规内容三表）
├── docs/                     # 演示脚本、验证报告、部署与安全清单、使用说明书与截图
├── .streamlit/config.toml    # 浅色蓝白主题与 Streamlit 配置
├── .env / .env.example       # 模型与 DeepSeek API 配置（.env 不入库，含密钥时保持 600 权限）
├── requirements.txt
└── run_demo.sh
```

## 已知限制（务必如实展示）

- **合成数据的异常是脚本按规则注入的**，自检 3/3 命中只能验证规则链路，不能说明真实场景的召回/误报水平。
- R3“多人共用账号”是弱信号：家庭成员共用、代领等都可能触发，需人工核实；合成数据中特意保留了一个此类正常情形。
- 公开采购数据只覆盖“文宣文旅行业信息化采购”，并非全部政府采购；`is_it` 全为 true；中标单位字段覆盖有限。
- P1/P3 依赖的法规网页为公开转载页快照，正式使用前需核对官方最新版本。
- P2 语义层只支持**聚合/分组问数**；明细/记录类问题自动回退到示例库。P2 的 40 题是内部自建评测，不等于真实业务泛化能力。
- P3 结构化生成通过事实/引用绑定校验，但校验只保证“有据、格式合规”，不判断条款的裁量适用性；仍需人工审核。
- 本地 3B 模型会占用数 GB 内存，首轮加载较慢；0.5B 可作降级，但质量明显更低。
- 新表接入与 `vehicle_usage` 是**模拟流程**；并未覆盖所有数据源接入、全量权限治理和自动化血缘。`vehicle` 领域不在基础 40 题评测内，只做了少量语义问数验证。
- 法规内容维护目前是**单管理员演示**：有版本记录/回滚，但没有 SSO/RBAC、发布审批、生效日期调度；其他资产尚无同类在线编辑。DuckDB 是单写者嵌入式库，不适合作为多用户生产内容主库。
- 工作台“最近操作”是演示级 JSONL 记录，不是正式审计；本演示系统**没有**接入真实纪检业务系统、没有做多用户权限、SSO、导出审批和生产审计，生产化前必须补齐。

## 许可与归属

- 公开采购数据聚合仓库：`songweilovelj-cyber/culture-procurement-monitor`（MIT；数据来自中国政府采购网公开公告）。
- 法规文本：中国政府网、中国人大网、最高人民检察院、12388 等公开页面。
- 本演示系统中的合成数据、应用代码为本项目原创；`grill-me` skill 改编自 `mattpocock/skills`（MIT），见工作区 `.dsh/skills/grill-me/` 与全局 `~/.dsh/skills/grill-me/`。
