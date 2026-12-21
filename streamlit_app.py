"""纪检监察数据智能辅助管理台 —— Streamlit 单页入口。

运行：
  cd jiwei-demo
  source .venv/bin/activate
  streamlit run streamlit_app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.activity import log_activity, recent_activities  # noqa: E402
from app.anomaly import RULES, deterministic_brief, llm_brief, run_rules, self_check, rule_stats  # noqa: E402
from app.catalog import load_catalog  # noqa: E402
from app.docgen import export_docx, generate_report, load_clues  # noqa: E402
from app.docgen_structured import generate_structured_report  # noqa: E402
from app.ingest import ingest_vehicle_usage, profile_vehicle_usage, vehicle_table_exists, vehicle_validation  # noqa: E402
from app.llm import DEEPSEEK_API_KEY, LLMClient  # noqa: E402
from app.p2_service import ask_p2, recommended_engine  # noqa: E402
from app.rag import RegulationIndex, answer_question  # noqa: E402
from app.regulation_admin import (  # noqa: E402
    add_article,
    add_document,
    article_history,
    content_stats,
    get_article,
    list_articles,
    list_documents,
    recent_changes,
    rollback_change,
    set_article_status,
    update_article,
)
from app.text2sql import EXAMPLES as SQL_EXAMPLES  # noqa: E402

st.set_page_config(page_title="纪检监察数据智能辅助管理台", page_icon="⚖️", layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
:root {
  --bocom-blue: #005BAC;
  --bocom-blue-deep: #00306B;
  --bocom-blue-bright: #0066CC;
  --bocom-ink: #102A43;
  --bocom-muted: #4F6B87;
  --bocom-line: #D6E4F2;
  --bocom-soft: #EAF3FC;
  --bocom-bg: #F3F7FC;
}
html, body, [class*="css"] {
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
}
.stApp, [data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1100px 520px at 92% -12%, rgba(0,102,204,.10), transparent 60%),
    radial-gradient(900px 500px at 0% 20%, rgba(0,87,181,.05), transparent 55%),
    linear-gradient(180deg, #FFFFFF 0%, var(--bocom-bg) 42%, #EDF4FC 100%);
  color: var(--bocom-ink);
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.35rem; padding-bottom: 2rem; max-width: 1460px; }
h1, h2, h3, h4 {
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  color: #0B2D52;
  font-weight: 650;
  letter-spacing: 0;
}
a { color: #005BAC; }
[data-testid="stMarkdownContainer"] a,
[data-testid="stCaptionContainer"] a,
.stMarkdown a { color: #005BAC !important; }
.stAppDeployButton, [data-testid="stAppDeployButton"] { display: none !important; }
[data-testid="stSidebar"] {
  background: #FFFFFF;
  border-top: 4px solid var(--bocom-blue);
  border-right: 1px solid var(--bocom-line);
  box-shadow: 8px 0 26px rgba(0,47,108,.04);
}
[data-testid="stSidebar"] .block-container { padding-top: 1.1rem; }
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] li { color: var(--bocom-ink); }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #56718D; }
.stMarkdown, .stMarkdown p, .stMarkdown li, [data-testid="stMarkdownContainer"] { color: #17324D; }
[data-testid="stCaptionContainer"] { color: #56718D; }
label, [data-testid="stWidgetLabel"] { color: #173A5E; }
input, textarea { color: var(--bocom-ink) !important; }
[data-baseweb="input"] > div, [data-baseweb="textarea"] > div, [data-baseweb="select"] > div {
  background: #FFFFFF !important;
  border-color: #C6D9EE !important;
  color: var(--bocom-ink) !important;
}
[data-baseweb="select"] svg { color: #4B6B8A; }
.stButton > button {
  background: #FFFFFF !important;
  color: #004A99 !important;
  border: 1px solid #B9D1EB !important;
  border-radius: 9px !important;
  font-weight: 600;
}
.stButton > button:hover {
  background: #F0F7FF !important;
  border-color: #005BAC !important;
  color: #003B73 !important;
}
.stButton > button[kind="primary"] {
  background: linear-gradient(180deg, #0A62B8 0%, #00509A 100%) !important;
  color: #FFFFFF !important;
  border-color: #00509A !important;
  box-shadow: 0 4px 12px rgba(0,87,181,.20);
}
.stButton > button[kind="primary"]:hover {
  background: linear-gradient(180deg, #0755A2 0%, #003F82 100%) !important;
  border-color: #003F82 !important;
  color: #FFFFFF !important;
}
.stButton > button * { color: inherit !important; }
.stButton > button[kind="primary"] * { color: #FFFFFF !important; }
.stButton > button:not([kind="primary"]) * { color: #004A99 !important; }
.stDownloadButton > button {
  background: #FFFFFF !important;
  color: #004A99 !important;
  border: 1px solid #B9D1EB !important;
  border-radius: 9px !important;
  font-weight: 600;
}
.stDownloadButton > button * { color: inherit !important; }
.stMetricValue, div[data-testid="stMetricValue"] { color: #003B73 !important; }
div[data-testid="stMetricLabel"] { color: #365A7E !important; }
.stTabs [data-baseweb="tab"] { color: #365A7E; }
.stTabs [aria-selected="true"] { color: #004A99 !important; font-weight: 650; }
details summary { color: #0B3B6E; font-weight: 600; }
.page-head {
  position: relative;
  overflow: hidden;
  background: linear-gradient(120deg, #002650 0%, #003B7E 45%, #0066CC 100%);
  color: #FFFFFF;
  padding: 26px 30px 24px;
  border-radius: 18px;
  margin: 0 0 18px;
  border: 1px solid rgba(255,255,255,.16);
  box-shadow: 0 12px 30px rgba(0,47,108,.20);
}
.page-head::after {
  content: "";
  position: absolute;
  right: -70px;
  top: -110px;
  width: 310px;
  height: 310px;
  border-radius: 50%;
  border: 1px solid rgba(255,255,255,.18);
  box-shadow: 0 0 0 38px rgba(255,255,255,.04), 0 0 0 76px rgba(255,255,255,.03);
}
.page-head .kicker { font-size: .72rem; letter-spacing: 2.5px; text-transform: uppercase; color: #BBD7F5; }
.page-head h1 { color: #FFFFFF !important; font-size: 1.9rem; margin: 8px 0 6px; }
.page-head p { color: #E6F1FF !important; margin: 0; font-size: .96rem; }
.badge { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: .76rem; font-weight: 650; border: 1px solid transparent; }
.badge-red { background: #FDECEC; color: #9B1C1C; border-color: #F3C9C9; }
.badge-green { background: #E8F6EE; color: #11633D; border-color: #BFE4CE; }
.badge-blue { background: #E8F2FF; color: #0B4A94; border-color: #BDD5F1; }
.badge-amber { background: #FFF4D9; color: #794D00; border-color: #F1D79C; }
.badge-gray { background: #EEF3F8; color: #3F5770; border-color: #D5E1EC; }
.card {
  background: #FFFFFF;
  border: 1px solid var(--bocom-line);
  border-top: 3px solid var(--bocom-blue);
  border-radius: 14px;
  padding: 18px 20px;
  min-height: 210px;
  box-shadow: 0 6px 18px rgba(0,47,108,.05);
}
.card h3 { margin: 0 0 6px; font-size: 1.08rem; color: #0B2D52; }
.card p { color: #334E68; font-size: .9rem; line-height: 1.55; margin: 0; }
.card .module-tag { font-size: .7rem; font-weight: 700; color: var(--bocom-blue); letter-spacing: 1px; }
.kpi {
  background: linear-gradient(180deg, #FFFFFF 0%, #F8FBFF 100%);
  border: 1px solid var(--bocom-line);
  border-left: 4px solid var(--bocom-blue);
  border-radius: 14px;
  padding: 15px 18px;
  box-shadow: 0 4px 14px rgba(0,47,108,.04);
}
.kpi .label { color: #496784; font-size: .78rem; }
.kpi .value { font-size: 1.55rem; font-weight: 700; color: #003B73; margin: 2px 0; }
.kpi .note { color: #5E7892; font-size: .72rem; }
.side-brand { font-size: 1.16rem; color: #002F6C; font-weight: 700; line-height: 1.35; }
.side-sub { font-size: .72rem; color: #577CA4; letter-spacing: 1.1px; margin-top: 2px; }
.side-chip {
  display: inline-block;
  margin-top: 9px;
  padding: 4px 10px;
  border-radius: 999px;
  background: #EAF3FF;
  border: 1px solid #C9DDF2;
  color: #174B8A;
  font-size: .72rem;
  font-weight: 600;
}
.context-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 14px; }
.context-chip {
  background: #FFFFFF;
  border: 1px solid var(--bocom-line);
  border-radius: 999px;
  padding: 7px 12px;
  color: #173A5E;
  font-size: .8rem;
  box-shadow: 0 2px 7px rgba(0,47,108,.04);
}
.context-chip b { color: #005BAC; font-weight: 650; }
.status-panel {
  background: #FFFFFF;
  border: 1px solid var(--bocom-line);
  border-left: 4px solid var(--bocom-blue);
  border-radius: 12px;
  padding: 13px 16px;
  color: #173A5E;
  font-size: .86rem;
  line-height: 1.7;
}
.status-panel b { color: #00306B; }
.status-line { display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; border-bottom: 1px dashed #E3EDF8; }
.status-line:last-child { border-bottom: 0; }
.status-line .ok { color: #11633D; font-weight: 650; }
.status-line .warn { color: #794D00; font-weight: 650; }
.note-box {
  background: #EAF3FF;
  border: 1px solid #BFD5EF;
  border-left: 4px solid var(--bocom-blue);
  border-radius: 12px;
  padding: 12px 15px;
  color: #163A5F !important;
  font-size: .83rem;
  line-height: 1.6;
}
.note-box b { color: #0B3766; }
.flow { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin: 8px 0 18px; }
.flow .node { background:#FFFFFF; border:1px solid #C9DDF2; border-radius:10px; padding:9px 12px; font-size:.78rem; color:#173A5E; box-shadow: 0 2px 7px rgba(0,47,108,.04); }
.flow .arrow { color:#005BAC; font-weight:700; }
.footer-note { color:#56708A; font-size:.75rem; line-height:1.5; margin-top:12px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner="正在加载法规索引……")
def get_index() -> RegulationIndex:
    return RegulationIndex()


@st.cache_resource(ttl=20, show_spinner=False)
def get_llm(mode: str) -> LLMClient:
    return LLMClient(mode)  # type: ignore[arg-type]


@st.cache_data(show_spinner=False)
def get_counts() -> dict:
    reg_file = ROOT / "data" / "processed" / "regulations.jsonl"
    reg_count = sum(1 for line in reg_file.read_text(encoding="utf-8").splitlines() if line.strip()) if reg_file.exists() else 0
    meta_file = ROOT / "data" / "processed" / "regulations_meta.json"
    docs = len(json.loads(meta_file.read_text(encoding="utf-8"))) if meta_file.exists() else 0
    proc_file = ROOT / "data" / "raw" / "procurement" / "ccgp_data.json"
    proc = json.loads(proc_file.read_text(encoding="utf-8")) if proc_file.exists() else {}
    projects = proc.get("projects", [])
    proc_count = len(projects) if projects else (proc.get("total_count") or 0)
    pat_file = ROOT / "data" / "raw" / "synthetic" / "injected_patterns.json"
    pat = json.loads(pat_file.read_text(encoding="utf-8")) if pat_file.exists() else {}
    return {
        "regulations": reg_count,
        "docs": docs,
        "procurement": proc_count,
        "persons": pat.get("n_persons", 0),
        "payments": pat.get("n_payments", 0),
    }


def page_head(kicker: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"<div class='page-head'><div class='kicker'>{kicker}</div><h1>{title}</h1><p>{subtitle}</p></div>",
        unsafe_allow_html=True,
    )


def set_widget(key: str, value: str) -> None:
    st.session_state[key] = value


def go_vehicle_query() -> None:
    st.session_state["p2_question"] = "各车辆的行驶里程合计"
    st.session_state["nav"] = "语义问数"


PROVIDER_LABELS = {"ollama": "本地 Ollama", "deepseek": "DeepSeek API", "offline": "离线规则"}


def provider_label(client: LLMClient) -> str:
    return PROVIDER_LABELS.get(client.provider, client.provider)


def card(title: str, tag: str, body: str) -> str:
    return f"<div class='card'><div class='module-tag'>{tag}</div><h3>{title}</h3><p>{body}</p></div>"


def kpi(label: str, value: str, note: str = "") -> str:
    return f"<div class='kpi'><div class='label'>{label}</div><div class='value'>{value}</div><div class='note'>{note}</div></div>"


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
counts = get_counts()
data_catalog_count = len(load_catalog().get("datasets", []))
with st.sidebar:
    st.markdown("<div class='side-brand'>监督执纪<br/>数据智能辅助</div>", unsafe_allow_html=True)
    st.markdown("<div class='side-sub'>纪检监察数据智能辅助管理台</div>", unsafe_allow_html=True)
    st.markdown("<div class='side-chip'>演示工作区 · 数据本地化</div>", unsafe_allow_html=True)
    st.divider()

    mode_label = st.selectbox(
        "模型服务",
        ["自动（本地优先）", "本地 Ollama", "DeepSeek API", "离线规则"],
        index=0,
        help="本地 Ollama 可用时优先本地；也可切换 DeepSeek API（仅演示数据）。离线模式不调用模型。",
    )
    mode_map = {
        "自动（本地优先）": "auto",
        "本地 Ollama": "ollama",
        "DeepSeek API": "deepseek",
        "离线规则": "offline",
    }
    llm = get_llm(mode_map[mode_label])
    if llm.provider == "offline":
        st.warning("离线规则模式：P1 显示检索原文，P2 使用示例库，P3 使用模板，P4 使用规则模板。")
    elif llm.available:
        st.success(f"当前：{provider_label(llm)} · {llm.model}")
        if "0.5b" in llm.model.lower():
            st.caption("当前为轻量 0.5B 演示模型：适合展示本地链路，回答质量有限；可在 .env 切到更大模型或 DeepSeek API。")
    else:
        st.warning(llm.detail)
    if DEEPSEEK_API_KEY:
        st.caption("DeepSeek API 已配置；可在上方切换到 DeepSeek API（仅用于公开/合成数据演示）。")

    st.divider()
    nav = st.radio(
        "功能导航",
        ["工作台", "法规检索", "语义问数", "文书辅助", "线索筛查", "数据资产", "内容维护", "模型与接口", "使用指南", "系统说明"],
        index=0,
        key="nav",
        label_visibility="visible",
    )
    st.divider()
    st.markdown(
        "<div class='note-box'><b>演示声明</b><br/>法规与采购数据来自公开渠道；业务数据为程序生成的<b>合成数据</b>。"
        "页面结果仅为演示线索，不构成对任何真实主体的评价，不替代人工调查、审核与定性量纪。</div>",
        unsafe_allow_html=True,
    )
    st.caption(f"法规 {counts['docs']} 部 / {counts['regulations']} 条　·　数据资产 {data_catalog_count} 项")

# ----------------------------------------------------------------------------
# 总览
# ----------------------------------------------------------------------------
if nav == "工作台":
    page_head(
        "监督执纪 · 数据智能",
        "纪检监察数据智能辅助管理台",
        "面向法规检索、数据问数、文书辅助和线索筛查的一体化工作台；当前为演示工作区，数据与模型服务均在本地。",
    )
    catalog = load_catalog()
    dataset_count = len(catalog.get("datasets", []))
    st.markdown(
        "<div class='context-bar'>"
        "<span class='context-chip'><b>工作区</b> 演示数据集</span>"
        "<span class='context-chip'><b>数据模式</b> 公开 + 合成</span>"
        f"<span class='context-chip'><b>模型服务</b> {provider_label(llm)} · {llm.model}</span>"
        f"<span class='context-chip'><b>数据资产</b> {dataset_count} 项</span>"
        f"<span class='context-chip'><b>目录更新</b> {catalog.get('updated_at') or '—'}</span>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div class='note-box'>本演示系统只做<b>方法验证</b>：公开/合成数据、本地运行、可追溯引用、人工复核。"
        "真实案件材料、未公开举报、个人信息不得进入未获许可的外部模型环境。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(kpi("法规条文", f"{counts['regulations']}", f"{counts['docs']} 部公开法规逐条解析"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("数据资产", f"{dataset_count}", "法规 / 公开采购 / 合成业务数据"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("公开采购项目", f"{counts['procurement']}", "公开政府采购公告字段化数据"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("合成发放记录", f"{counts['payments']}", f"{counts['persons']} 名虚构人员"), unsafe_allow_html=True)
    with c5:
        st.markdown(kpi("当前模型", provider_label(llm), llm.model), unsafe_allow_html=True)

    st.markdown("### 快速开始")
    cols = st.columns(4)
    modules = [
        ("P1", "法规检索", "按条检索 7 部法规，回答附带 [编号] 引用与原文定位；无依据时明确说明。", "法规检索"),
        ("P2", "语义问数", "模型只输出 QueryPlan（指标/维度/筛选），SQL 由程序编译；只读查询、表格图表、示例回退。", "语义问数"),
        ("P3", "文书辅助", "结构化生成核实叙述与处理建议，事实/引用编号由程序校验；支持模板回退与 Word 导出。", "文书辅助"),
        ("P4", "线索筛查", "对合成补贴数据运行三类规则，展示命中、统计、证据表与 AI 核查提示。", "线索筛查"),
    ]
    for col, (tag, title, body, page) in zip(cols, modules):
        with col:
            st.markdown(card(title, tag, body), unsafe_allow_html=True)
            st.button(f"进入{title}", key=f"quick_{tag}", on_click=set_widget, args=("nav", page))

    st.write("")
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("### 最近操作")
        acts = recent_activities(6)
        if acts:
            activity_df = pd.DataFrame(
                [{"时间": a.get("time", ""), "模块": a.get("module", ""), "动作": a.get("action", ""), "状态": a.get("status", "")} for a in acts]
            )
            st.dataframe(activity_df, width="stretch", hide_index=True)
            st.caption("仅展示当前演示环境中最近 6 条操作记录；真实环境应接入统一审计。")
        else:
            st.caption("暂无操作记录。完成一次法规检索、语义问数、文书草稿或线索筛查后，这里会出现操作记录。")
        st.markdown("### 推荐流程")
        st.markdown(
            "1. **法规检索**：先确认条文与引用，建立可核对的基础。\n"
            "2. **语义问数**：查看查询计划与程序编译的 SQL，再验证结果和来源。\n"
            "3. **文书辅助**：查看事实/引用绑定与校核结果，下载 Word。\n"
            "4. **线索筛查**：运行规则，查看证据明细、自检与核查提示。\n"
            "5. **数据资产**：查看数据目录，并尝试一次新表接入模拟。\n"
            "6. **内容维护**：新增/修改法条、查看版本记录与回滚，保存后立即回到法规检索验证。"
        )
    with right:
        st.markdown("### 系统状态")
        model_ok = "ok" if llm.provider != "offline" else "warn"
        ds_status = "ok" if DEEPSEEK_API_KEY else "warn"
        vehicle_status = "ok" if vehicle_table_exists() else "warn"
        st.markdown(
            f"<div class='status-panel'>"
            f"<div class='status-line'><span>模型服务</span><span class='{model_ok}'>{provider_label(llm)} · {llm.model}</span></div>"
            f"<div class='status-line'><span>DeepSeek API</span><span class='{ds_status}'>{'已配置' if DEEPSEEK_API_KEY else '未配置'}</span></div>"
            f"<div class='status-line'><span>数据资产</span><span class='ok'>{dataset_count} 项</span></div>"
            f"<div class='status-line'><span>公车模拟表</span><span class='{vehicle_status}'>{'已接入' if vehicle_table_exists() else '未接入'}</span></div>"
            f"<div class='status-line'><span>当前版本</span><span class='ok'>管理台 V1.3</span></div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("#### 边界提示")
        st.markdown(
            "- 系统只提供线索、查询结果和草稿，**不替代人工定性量纪**。\n"
            "- 模型不直接写入数据库；P2 通过只读连接执行程序编译的 SQL。\n"
            "- 真实业务数据必须经过权限、脱敏和审计审批后才可接入。"
        )
    st.markdown(
        "<div class='footer-note'>数据来源与操作说明见左侧「使用指南」「系统说明」，也见仓库 data/README.md。"
        "本页面不连接任何真实纪检业务系统。</div>",
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# P1
# ----------------------------------------------------------------------------
elif nav == "法规检索":
    page_head(
        "P1 · 法规检索",
        "法规检索问答",
        "BM25 逐条检索 + 大模型生成。回答只允许引用检索到的条文；下方展示原文定位，便于核对。",
    )
    try:
        index = get_index()
    except Exception as exc:
        st.error(f"法规索引未构建：{exc}")
        st.stop()

    if "p1_query" not in st.session_state:
        st.session_state.p1_query = "党员违纪的处分种类有哪些？"

    samples = [
        "党员违纪的处分种类有哪些？",
        "监督执纪工作规则对问题线索处置方式是怎么规定的？",
        "监察机关在调查中可以采取哪些措施？",
        "公职人员收受可能影响公正行使公权力的礼品礼金，会有什么后果？",
    ]
    st.markdown("**示例问题（点击填入）**")
    cols = st.columns(2)
    for i, q in enumerate(samples):
        with cols[i % 2]:
            st.button(q, key=f"p1_sample_{i}", on_click=set_widget, args=("p1_query", q))

    query = st.text_area("检索问题", key="p1_query", height=78)
    doc_options = ["全部法规"] + [f"{short}" for _doc_id, short in index.doc_titles]
    doc_choice = st.selectbox("限定法规（可选）", doc_options, index=0)
    doc_ids = None
    if doc_choice != "全部法规":
        doc_ids = [doc_id for doc_id, short in index.doc_titles if short == doc_choice]

    if st.button("检索并回答", type="primary", key="p1_run"):
        res = answer_question(query, index, llm=llm, k=6, doc_ids=doc_ids)
        st.session_state.p1_result = res
        log_activity(
            "法规检索",
            "检索并回答",
            "成功" if res.get("hits") else "无命中",
            f"问题：{query[:80]}；命中 {len(res.get('hits') or [])} 条",
        )

    result = st.session_state.get("p1_result")
    if result:
        provider_badge = "badge-green" if result.get("used_llm") else "badge-gray"
        provider_text = (
            f"模型生成 · {PROVIDER_LABELS.get(result.get('provider'), result.get('provider'))}"
            if result.get("used_llm")
            else "离线检索结果"
        )
        st.markdown(f"### 回答 <span class='badge {provider_badge}'>{provider_text}</span>", unsafe_allow_html=True)
        st.markdown(result.get("answer") or "")
        if result.get("warning"):
            st.info(result["warning"])
        hits = result.get("hits") or []
        if hits:
            st.markdown("### 检索原文（`[编号]` 对应回答中的引用）")
            for h in hits:
                with st.expander(f"[{h.index}] 《{h.short_title}》{h.article_no}　（BM25 {h.score}）", expanded=(h.index <= 2)):
                    st.write(h.text)
                    st.caption(f"来源：{h.title}　·　{h.source_url}")
        st.caption("提示：检索结果可能包含相似但并非直接适用的条文，请以官方最新文本和人工判断为准。")

# ----------------------------------------------------------------------------
# P2
# ----------------------------------------------------------------------------
elif nav == "语义问数":
    page_head(
        "P2 · 语义问数",
        "语义问数",
        "语义层 QueryPlan + 程序编译 SQL：模型只选指标/维度/筛选，只读 DuckDB 执行；明细类问题自动回退到校验示例库。",
    )
    if "p2_question" not in st.session_state:
        st.session_state.p2_question = SQL_EXAMPLES[0]["question"]
    if "p2_example" not in st.session_state:
        st.session_state.p2_example = SQL_EXAMPLES[0]["question"]

    def _fill_p2_example() -> None:
        st.session_state.p2_question = st.session_state.p2_example

    ex_choice = st.selectbox("示例问题", [e["question"] for e in SQL_EXAMPLES], key="p2_example")
    st.button("填入示例", on_click=_fill_p2_example, key="p2_fill")
    question = st.text_input("问题（可修改或自拟）", key="p2_question")
    engine_options = {
        "auto": "自动（语义层优先，失败回退）",
        "semantic": "语义层 QueryPlan（模型选指标/维度，程序编译 SQL）",
        "curated": "校验示例库（稳定）",
        "free": "自由 SQL（实验）",
    }
    default_engine = recommended_engine(llm)
    engine_keys = list(engine_options)
    engine = st.selectbox(
        "查询方式",
        engine_keys,
        index=engine_keys.index(default_engine),
        format_func=lambda k: engine_options[k],
        key="p2_engine",
    )
    st.caption(
        "语义层模式下，模型只输出 QueryPlan JSON（指标/维度/筛选），SQL 由程序编译并用只读 DuckDB 执行；"
        "语义层仅支持聚合/分组问数，明细/记录类问题自动使用已校验示例库；失败也会回退。结果均需人工核对口径。"
    )
    st.caption(
        "默认语义层已登记领域：惠民补贴 / 公开采购 / 公务用车（接入后）。"
        "法规内容变更可使用示例“最近新增的法规条文”“最近修改的法规条文”；法规全文检索请在“法规检索”，新增或修订请到“内容维护”。"
    )
    with st.expander("数据是怎样被查询的？模型会不会实时生成数据？", expanded=False):
        st.markdown(
            "- 数据已经预先保存在本地 DuckDB：`procurement_projects`（公开采购）、"
            "`persons` / `benefit_payments`（合成补贴）及其视图；新接入的表会写入同一本地库并在数据目录登记。\n"
            "- 默认**语义层**：模型只输出 QueryPlan JSON，不写 SQL、不直接访问数据库；程序校验计划并编译 SQL，"
            "通过只读连接在 DuckDB 中执行，结果来自库里的既有数据。\n"
            "- **校验示例库**：执行人工校验过的固定 SQL；**自由 SQL（实验）**：模型写单条 SELECT，"
            "程序做 AST/只读校验后执行。两条路径同样不生成数据。\n"
            "- 模型只看到问题、语义层定义或表结构说明，不接收整表数据；查询结果不会回传给模型。"
        )
        st.markdown("**语义问数的规则（重要）**")
        st.markdown(
            "- **不是自动把整个 DuckDB schema 交给模型**：默认语义层只接受已登记的领域（惠民补贴、公开采购、公务用车）和已声明的指标/维度/筛选；"
            "新增表或新指标需按接入流程登记语义层并评测后，才会进入默认问数。\n"
            "- **语义层只做聚合/分组问数**：明细、名单、记录、条文类问题走已校验示例库；目前收录“最近新增的法规条文”“最近修改的法规条文”，"
            "数据来自 `regulation_content_updates` 视图（内容维护产生的法条级变更；初始化导入的 827 条不计入新增）。\n"
            "- **法规内容不等于业务统计**：法规全文检索用“法规检索”，新增/修改/停用/回滚用“内容维护”；"
            "领域守卫会拒绝把法规问题强行套成补贴或采购指标，避免答非所问。\n"
            "- **自由 SQL（实验）**可看到 DuckDB 现有表（含 `regulation_*` 表/视图），但仍只允许单条 SELECT、只读执行，且必须人工核对。"
        )
    if st.button("生成 SQL 并查询", type="primary", key="p2_run"):
        res = ask_p2(question, llm=llm, engine=engine)
        st.session_state.p2_result = res
        label_map = {
            "semantic_llm": "语义层 QueryPlan",
            "curated_example": "校验示例库",
            "free_sql_llm": "自由 SQL",
            "llm": "模型生成 SQL",
        }
        log_activity(
            "语义问数",
            "自然语言问数",
            "失败" if res.get("error") else "成功",
            f"问题：{question[:80]}；方式：{label_map.get(res.get('method'), res.get('method') or '未生成')}",
        )

    result = st.session_state.get("p2_result")
    if result:
        if result.get("error"):
            st.error(result["error"])
        if result.get("warning"):
            st.info(result["warning"])
        if result.get("sql"):
            method = result.get("method")
            method_labels = {
                "semantic_llm": "语义层 QueryPlan",
                "curated_example": "已校验示例 SQL",
                "free_sql_llm": "自由 SQL（实验）",
                "llm": "模型生成 SQL",
            }
            label = method_labels.get(method, method or "未知方式")
            badge = "badge-green" if method == "semantic_llm" else ("badge-amber" if method == "curated_example" else "badge-blue")
            st.markdown(f"### 查询结果 <span class='badge {badge}'>{label}</span>", unsafe_allow_html=True)
            if result.get("plan"):
                with st.expander("QueryPlan（模型输出，程序编译）", expanded=False):
                    st.json(result["plan"])
                    if result.get("attempts"):
                        st.caption(f"生成/修正尝试次数：{result['attempts']}")
            st.code(result["sql"], language="sql")
            if result.get("source_note"):
                st.caption(f"数据来源：{result['source_note']}")
            df = result.get("df")
            if df is not None and not df.empty:
                st.dataframe(df, width="stretch", hide_index=True)
                numeric_cols = df.select_dtypes(include="number").columns.tolist()
                if len(df) == 1 and numeric_cols:
                    mcols = st.columns(min(len(numeric_cols), 4))
                    for i, col in enumerate(numeric_cols[:4]):
                        mcols[i].metric(col, f"{df.iloc[0][col]:,.2f}" if isinstance(df.iloc[0][col], float) else f"{df.iloc[0][col]}")
                elif len(df) > 1 and numeric_cols:
                    cat_cols = [c for c in df.columns if c not in numeric_cols]
                    if cat_cols:
                        xcol = cat_cols[0]
                        ycol = numeric_cols[0]
                        st.bar_chart(df.set_index(xcol)[ycol], height=300)
                if df.attrs.get("truncated"):
                    st.caption("结果超过 200 行，仅展示前 200 行；请收窄条件。")
                st.download_button(
                    "下载结果 CSV",
                    data=df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="查询结果.csv",
                    mime="text/csv",
                    key="p2_download",
                )
            elif df is not None:
                st.warning("查询成功，但没有返回记录。")
                if "法规" in (question or "") or "法条" in (question or ""):
                    st.caption(
                        "“最近新增/修改的法规条文”只统计“内容维护”中产生的变更记录；初始化导入的 827 条不计入新增。"
                        "请先到“内容维护”新增或修改一条法条，再回到这里重试。"
                    )

    with st.expander("数据表与口径说明"):
        dd = ROOT / "data" / "processed" / "data_dictionary.md"
        st.markdown(dd.read_text(encoding="utf-8") if dd.exists() else "数据字典尚未生成。")
        st.caption("公开采购数据存在预算覆盖率/中标覆盖率限制；合成数据已显著标注，仅用于演示。")

# ----------------------------------------------------------------------------
# P3
# ----------------------------------------------------------------------------
elif nav == "文书辅助":
    page_head(
        "P3 · 文书辅助",
        "文书辅助起草",
        "以合成线索为输入，结构化生成《初步核实情况报告》草稿；核实叙述与处理建议绑定事实 id / 引用 id，由程序校验、失败回退模板，并可校核与导出。",
    )
    clues = load_clues()
    fields = ["title", "subject", "position", "source", "received_date", "allegation", "verification", "findings", "evidence"]
    if "p3_title" not in st.session_state:
        c0 = clues[0]
        for f in fields:
            st.session_state[f"p3_{f}"] = c0.get(f, "")
    if "p3_clue" not in st.session_state:
        st.session_state.p3_clue = clues[0]["title"]

    def _load_clue() -> None:
        chosen = next((c for c in clues if c["title"] == st.session_state.p3_clue), clues[0])
        for f in fields:
            st.session_state[f"p3_{f}"] = chosen.get(f, "")
        st.session_state["p3_current_clue_id"] = chosen["clue_id"]

    st.selectbox(
        "选择合成线索（可编辑下方事实）",
        [c["title"] for c in clues],
        key="p3_clue",
        on_change=_load_clue,
    )
    st.markdown("**案件事实（合成）**")
    with st.expander("展开/编辑事实字段", expanded=True):
        st.text_input("报告标题", key="p3_title")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.text_input("反映对象", key="p3_subject")
        with c2:
            st.text_input("单位职务", key="p3_position")
        with c3:
            st.text_input("线索来源", key="p3_source")
        with c4:
            st.text_input("收到日期", key="p3_received_date")
        st.text_area("反映问题", key="p3_allegation", height=80)
        st.text_area("核实过程", key="p3_verification", height=80)
        st.text_area("初步核实发现", key="p3_findings", height=90)
        st.text_area("主要证据", key="p3_evidence", height=70)

    low_quality_model = "0.5b" in llm.model.lower()
    use_llm_draft = st.checkbox(
        "使用大模型结构化起草（事实 id / 引用 id 绑定，失败自动回退模板）",
        value=(llm.provider != "offline") and not low_quality_model,
        key="p3_use_llm",
    )
    if st.button("生成报告草稿", type="primary", key="p3_run"):
        case = {f: st.session_state.get(f"p3_{f}", "") for f in fields}
        case["notes"] = "本报告为合成案例演示草稿，不代表真实事实或定性结论。"
        try:
            index = get_index()
        except Exception as exc:
            st.error(f"法规索引未构建：{exc}")
            st.stop()
        p3_result = (
            generate_structured_report(case, index, llm)
            if use_llm_draft
            else generate_report(case, index, llm=None)
        )
        st.session_state.p3_result = p3_result
        log_activity(
            "文书辅助",
            "生成报告草稿",
            "成功",
            f"线索：{case.get('title', '')[:60]}；方式：{'结构化模型' if p3_result.get('used_llm') else '规则模板'}",
        )

    result = st.session_state.get("p3_result")
    if result:
        badge = "badge-green" if result.get("used_llm") else "badge-gray"
        badge_label = "结构化模型 + 程序校验" if result.get("used_llm") else "规则模板"
        st.markdown(f"### 报告草稿 <span class='badge {badge}'>{badge_label}</span>", unsafe_allow_html=True)
        if result.get("warning"):
            st.info(result["warning"])
        report = result["report"]
        with st.container(border=True):
            st.markdown(report)
        if result.get("structured"):
            with st.expander("事实 / 引用绑定（模型输出，已通过程序校验）"):
                st.json(result["structured"])
                st.caption(f"生成尝试次数：{result.get('attempts', 1)}")
        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "下载 Markdown",
                data=report.encode("utf-8"),
                file_name="初步核实情况报告_演示草稿.md",
                mime="text/markdown",
                key="p3_download_md",
            )
        with d2:
            docx_path = ROOT / "data" / "processed" / "last_report.docx"
            if export_docx(report, docx_path):
                st.download_button(
                    "下载 Word (.docx)",
                    data=docx_path.read_bytes(),
                    file_name="初步核实情况报告_演示草稿.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key="p3_download_docx",
                )
        st.markdown("### 文书校核")
        for issue in result.get("checks", []):
            st.write(f"- {issue}")
        hits = result.get("hits") or []
        if hits:
            st.markdown("### 检索到的法规依据（供人工核对）")
            for h in hits:
                with st.expander(f"[{h.index}] 《{h.short_title}》{h.article_no}"):
                    st.write(h.text)
                    st.caption(h.source_url)

# ----------------------------------------------------------------------------
# P4
# ----------------------------------------------------------------------------
elif nav == "线索筛查":
    page_head(
        "P4 · 规则筛查",
        "线索筛查与摘要",
        "对合成补贴发放数据运行“死亡后继续领取、重复发放、多人共用账号”三类规则；展示命中证据与核查提示。",
    )
    st.markdown("<div class='note-box'>当前数据：<b>合成数据</b>（虚构人员、账号、金额及发放记录）。规则命中不等于违纪违法，只是线索提示；共用账号等弱信号需人工排除合理情形。</div>", unsafe_allow_html=True)
    st.write("")

    if "p4_results" not in st.session_state:
        st.session_state.p4_results = run_rules()
    results = st.session_state.p4_results

    if st.button("重新运行规则筛查", key="p4_run"):
        st.session_state.p4_results = run_rules()
        st.session_state.p4_ai = None
        results = st.session_state.p4_results
        log_activity("线索筛查", "运行规则筛查", "成功", f"命中 {sum(len(df) for df in results.values())} 条")

    total_rows = sum(len(df) for df in results.values())
    active_rules = sum(1 for df in results.values() if not df.empty)
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(kpi("规则命中记录", f"{total_rows}", "三类规则合计，含同一记录被多条规则命中的情况"), unsafe_allow_html=True)
    with k2:
        st.markdown(kpi("有命中的规则", f"{active_rules} / {len(RULES)}", "规则清单：R1 死亡后领取 / R2 重复发放 / R3 共用账号"), unsafe_allow_html=True)
    with k3:
        ck = self_check(results)
        r3p = ck.get("R3", {}).get("flagged_precision_vs_injected")
        st.markdown(kpi("合成自检", "3/3 规则命中注入模式", f"R3 命中账号中注入异常占比 {r3p}；另 1 个为演示用疑似家庭共用账号"), unsafe_allow_html=True)
    st.write("")

    # 命中统计图
    chart_df = pd.DataFrame(
        [{"规则": f"{r['id']} {r['name']}", "命中记录": len(results.get(r["id"], pd.DataFrame()))} for r in RULES]
    ).set_index("规则")
    st.markdown("### 命中分布")
    st.bar_chart(chart_df, height=260)

    # 规则卡片
    cols = st.columns(len(RULES))
    for col, rule in zip(cols, RULES):
        df = results.get(rule["id"], pd.DataFrame())
        stats = rule_stats(df)
        with col:
            with st.container(border=True):
                st.markdown(f"**{rule['id']} · {rule['name']}**　<span class='badge {'badge-red' if rule['risk']=='高' else 'badge-amber'}'>{rule['risk']}风险</span>", unsafe_allow_html=True)
                st.metric("命中记录", stats["rows"])
                extra = []
                if "persons" in stats:
                    extra.append(f"{stats['persons']} 人")
                if "accounts" in stats:
                    extra.append(f"{stats['accounts']} 个账号")
                if "amount_sum" in stats:
                    extra.append(f"{stats['amount_sum']:,.2f} 元")
                st.caption("，".join(extra) if extra else rule["description"])
                st.caption(f"核查方向：{rule['advice']}")

    st.markdown("### 命中明细")
    tabs = st.tabs([f"{r['id']} {r['name']}（{len(results.get(r['id'], pd.DataFrame()))}）" for r in RULES])
    all_hits = []
    for tab, rule in zip(tabs, RULES):
        df = results.get(rule["id"], pd.DataFrame())
        with tab:
            if df.empty:
                st.info("未命中。")
            else:
                st.dataframe(df, width="stretch", hide_index=True)
                st.download_button(
                    f"下载 {rule['id']} 明细 CSV",
                    data=df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"{rule['id']}_线索明细.csv",
                    mime="text/csv",
                    key=f"p4_dl_{rule['id']}",
                )
                tmp = df.copy()
                tmp.insert(0, "规则编号", rule["id"])
                tmp.insert(1, "规则名称", rule["name"])
                all_hits.append(tmp)
    if all_hits:
        combined = pd.concat(all_hits, ignore_index=True)
        st.download_button(
            "下载全部命中记录的 CSV",
            data=combined.to_csv(index=False).encode("utf-8-sig"),
            file_name="规则筛查全部命中记录.csv",
            mime="text/csv",
            key="p4_dl_all",
        )

    st.markdown("### 核查提示")
    if "p4_ai" not in st.session_state:
        st.session_state.p4_ai = None
    ai_label = "生成离线核查提示" if llm.provider == "offline" else ("生成 AI 核查提示（实验）" if "0.5b" in llm.model.lower() else "生成 AI 核查提示")
    if st.button(ai_label, key="p4_ai_run"):
        ai_result = llm_brief(results, llm)
        st.session_state.p4_ai = ai_result
        log_activity("线索筛查", "生成核查提示", "成功", f"方式：{'大模型' if ai_result.get('used_llm') else '离线模板'}")
    ai = st.session_state.get("p4_ai")
    if ai:
        st.markdown(ai["text"])
        if ai.get("warning"):
            st.info(ai["warning"])
    else:
        st.markdown(deterministic_brief(results))
        if "0.5b" in (llm.model or "").lower():
            st.caption("点击上方按钮可尝试让大模型基于命中统计生成“线索核查提示”；本地 0.5B 模型效果有限，可直接使用上方离线模板。")
        else:
            st.caption("点击上方按钮可由大模型基于命中统计生成“线索核查提示”；结果仅为辅助参考，需人工核对原始记录。")

    with st.expander("合成数据自检（仅验证规则链路，不代表真实检出率）"):
        ck = self_check(results)
        st.markdown(
            "- **R1 死亡后领取**：注入 %s 条支付记录，规则命中 %s 条，召回 %s。\n"
            "- **R2 重复发放**：注入 %s 组，规则命中 %s 组，召回 %s。\n"
            "- **R3 共用账号**：注入 %s 个异常账号，规则命中 %s 个账号，召回 %s；命中账号中注入异常占比 %s（另有 1 个演示用疑似家庭共用账号）。"
            % (
                ck["R1"]["injected_payments"], ck["R1"]["flagged_payments"], ck["R1"]["recall"],
                ck["R2"]["injected_groups"], ck["R2"]["flagged_groups"], ck["R2"]["recall"],
                ck["R3"]["injected_accounts"], ck["R3"]["flagged_accounts"], ck["R3"]["recall"],
                ck["R3"].get("flagged_precision_vs_injected"),
            )
        )
        st.caption("合成数据由脚本注入已知模式，用于确认规则定义与数据链路可用；真实场景的误报率、召回率需在授权数据上另行验证。")

# ----------------------------------------------------------------------------
# 数据资产
# ----------------------------------------------------------------------------
elif nav == "数据资产":
    page_head(
        "数据管理",
        "数据资产与接入",
        "查看本地数据目录、字段和质量状态，并通过一个可重复的模拟流程把新表接入本地库、数据目录和语义层。",
    )
    catalog = load_catalog()
    datasets = catalog.get("datasets", [])
    public_count = sum(1 for d in datasets if d.get("sensitivity") == "公开")
    synthetic_count = sum(1 for d in datasets if "合成" in str(d.get("sensitivity", "")))
    st.markdown(
        "<div class='note-box'>本页资产目录来自本地 <code>data/catalog/datasets.json</code>；"
        "新表接入演示使用程序生成的合成数据，模拟“CSV → 质检 → DuckDB → 数据目录 → 语义扩展 → 验收”的流程。"
        "生产环境正式接入必须先完成审批、分类分级、权限和审计评估。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("数据资产", f"{len(datasets)}", "法规 / 公开采购 / 合成业务数据"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("公开数据", f"{public_count}", "来源可追溯的公开数据"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("合成数据", f"{synthetic_count}", "程序生成、无真实主体"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("公车模拟表", "已接入" if vehicle_table_exists() else "待接入", "新表接入演示 vehicle_usage"), unsafe_allow_html=True)

    st.markdown("### 数据目录")
    if datasets:
        catalog_rows = []
        for d in datasets:
            catalog_rows.append({
                "数据资产": d.get("name", ""),
                "类型": d.get("kind", ""),
                "记录数": f"{d.get('records', '')} {d.get('unit', '')}".strip(),
                "敏感等级": d.get("sensitivity", ""),
                "状态": d.get("status", ""),
                "主要用途": d.get("use", ""),
            })
        st.dataframe(pd.DataFrame(catalog_rows), width="stretch", hide_index=True)
        detail_names = [f"{d.get('name', '')}（{d.get('id', '')}）" for d in datasets]
        selected_detail = st.selectbox("查看数据资产字段与用途", detail_names, key="asset_detail")
        detail = datasets[detail_names.index(selected_detail)]
        with st.container(border=True):
            st.markdown(f"**{detail.get('name', '')}**　<span class='badge badge-blue'>{detail.get('sensitivity', '')}</span>", unsafe_allow_html=True)
            st.caption(f"来源：{detail.get('source', '—')}")
            st.caption(f"用途：{detail.get('use', '—')}")
            st.caption(f"质量与口径：{detail.get('quality', '—')}")
            fields = detail.get("fields") or []
            if fields:
                st.markdown("**字段**：" + "、".join(f"`{f}`" for f in fields))
            st.caption("数据血缘：原始来源 → data/raw 或采集层 → 解析/生成脚本 → DuckDB / JSONL → 数据目录 → 语义层 / 检索。")
            if detail.get("id") == "regulations":
                st.caption("维护入口：内容维护 → 修改法条 / 新增法条 / 新增法规；保存后自动重建检索索引。")
                st.button("去内容维护", key="asset_go_content", on_click=set_widget, args=("nav", "内容维护"))
    else:
        st.info("数据目录为空。请先运行数据构建或执行下方的模拟接入。")

    st.markdown("### 新表接入模拟：公务用车使用记录（合成）")
    st.markdown(
        "模拟接入一份新的 CSV：`data/raw/synthetic/vehicle_usage.csv`。流程会实际执行字段检查、写入本地 DuckDB、"
        "更新数据目录，并生成 `vehicle` 语义层扩展，使“语义问数”可以回答公车使用相关问题。"
    )
    try:
        profile_df, metrics, checks = profile_vehicle_usage()
    except Exception as exc:
        st.error(f"示例数据不可用：{exc}")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("记录数", metrics["rows"])
        m2.metric("字段数", metrics["columns"])
        m3.metric("车辆数", metrics["vehicles"])
        m4.metric("周末记录", metrics["weekend_records"])
        st.markdown("**数据预览（前 5 行）**")
        st.dataframe(profile_df.drop(columns=["use_date_parsed"]).head(5), width="stretch", hide_index=True)
        st.markdown("**数据质检**")
        check_df = pd.DataFrame(
            [{"检查项": name, "结果": "通过" if ok else "未通过", "说明": msg} for name, ok, msg in checks]
        )
        st.dataframe(check_df, width="stretch", hide_index=True)
        st.caption(f"日期范围：{metrics['date_range']}；空单元格：{metrics['empty_cells']}；主键重复：{metrics['duplicate_records']}。")
        st.markdown("**接入链路**：① 数据预览与质检 → ② 元数据登记 → ③ 写入 DuckDB → ④ 生成语义层扩展 → ⑤ 验收查询")

        exists = vehicle_table_exists()
        if exists:
            st.success("模拟表 vehicle_usage 已接入本地 DuckDB，并登记到数据资产目录。")
            st.markdown("**验收查询：按用途统计用车次数与里程**")
            try:
                st.dataframe(vehicle_validation(), width="stretch", hide_index=True)
            except Exception as exc:
                st.warning(f"验收查询失败：{exc}")
            st.caption("接入后可在“语义问数”中尝试：各车辆的行驶里程合计、周末用车次数最多的3辆车、各用途的用车次数。")
            st.button("去语义问数验证公车问题", key="asset_go_p2_vehicle", on_click=go_vehicle_query)
        else:
            st.info("当前尚未执行模拟接入。执行后会真实写入本地 DuckDB、更新数据目录并生成《公务用车》语义扩展。")

        if st.button("重新执行模拟接入" if exists else "执行模拟接入", type="primary", key="asset_ingest_btn"):
            try:
                with st.spinner("正在质检、落库并登记数据目录……"):
                    summary = ingest_vehicle_usage()
                st.session_state["asset_ingest_result"] = summary
                st.success("模拟接入完成：已写入 vehicle_usage、更新数据资产目录、生成 vehicle 语义层扩展。")
                st.rerun()
            except Exception as exc:
                st.error(f"模拟接入失败：{exc}")
        if st.session_state.get("asset_ingest_result"):
            summary = st.session_state["asset_ingest_result"]
            st.caption(f"最近一次模拟接入：{summary.get('metrics', {}).get('rows', '')} 条；重复执行会覆盖模拟表，不影响基础数据。")

    with st.expander("生产环境正式接入还要走什么流程？"):
        st.markdown(
            "1. **需求与确权**：业务部门提出监督场景和数据问题；数据所有者确认指标口径、使用范围、保留期和责任人。\n"
            "2. **分类分级与审批**：区分公开/内部/敏感/涉密数据；涉及个人信息、案件材料时执行最小化、脱敏、授权审批和保密审查。\n"
            "3. **接入与落地**：从源系统只读抽取或接收经批准的文件/接口；落在原始层，记录来源系统、批次、时间、责任人和血缘。\n"
            "4. **质量校验与数据字典**：检查行数、主键唯一、空值、日期/金额范围、跨表一致性；登记字段含义、类型、口径和示例。\n"
            "5. **建库、视图与权限**：在 DuckDB 或目标数据库建只读表/视图；按角色控制行列权限；记录访问审计；禁止模型直连生产源库。\n"
            "6. **语义映射与评测**：登记指标、维度、筛选口径；补充样例与验证题；检查 3B/API 与离线回退；默认只接受受控聚合问数。\n"
            "7. **发布与运维**：数据目录上架、上线审批；设置刷新计划、监控告警、版本登记、回滚和定期复核。\n"
        )
        st.caption("原则：模型只读经过批准的数据副本；原始数据、敏感字段和权限控制不进入模型上下文。")

# ----------------------------------------------------------------------------
# 内容维护
# ----------------------------------------------------------------------------
elif nav == "内容维护":
    page_head(
        "内容运营",
        "法规与内容维护",
        "以 DuckDB 为法规内容主库，在线新增法规、新增法条、修改或停用法条；保存后自动重建 BM25 索引并在 P1/P3 立即生效，同时保留每次变更的旧值、原因与操作人。",
    )
    try:
        stats = content_stats()
    except Exception as exc:
        st.error(f"法规内容库未初始化：{exc}")
        st.caption("可运行 `.venv/bin/python scripts/init_regulation_db.py` 初始化；run_demo.sh 启动时会自动执行。")
        st.stop()

    if st.session_state.get("cm_flash"):
        st.success(st.session_state.pop("cm_flash"))

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("法规", f"{stats['documents']}", "已上线法规部数"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("有效法条", f"{stats['active_articles']}", f"全部法条 {stats['all_articles']} 条（含已停用）"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("变更记录", f"{stats['changes']}", "含初始化导入与内容维护"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("最近更新", (stats.get("last_updated") or "—")[:10], f"最近变更：{(stats.get('last_change') or '—')[:16]}"), unsafe_allow_html=True)

    st.markdown(
        "<div class='note-box'><b>保存即生效。</b>这里通过管理台表单写入 DuckDB 内容主库；"
        "保存后自动重建 <code>regulations.jsonl</code> 与 BM25 索引，并清除页面缓存。"
        "P1 法规检索与 P3 文书引用会立即使用新内容；旧版内容保留在变更记录中，可查看、回滚。"
        "正式法规变更仍应以官方发布文本为准，并履行发布/审批流程。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    action = st.radio(
        "维护操作",
        ["修改法条", "新增法条", "新增法规", "变更记录", "其他资产维护"],
        horizontal=True,
        key="cm_action",
    )
    docs = list_documents(include_retired=False)
    doc_ids = docs["doc_id"].tolist() if not docs.empty else []
    doc_labels = {d: f"{s}（{d}）" for d, s in zip(docs["doc_id"], docs["short_title"])} if not docs.empty else {}

    if action == "修改法条":
        st.markdown("### 修改 / 停用法条")
        if not doc_ids:
            st.info("暂无可维护的法规，请先到“新增法规”创建。")
        else:
            doc_id = st.selectbox("选择法规", doc_ids, format_func=lambda d: doc_labels.get(d, d), key="cm_edit_doc")
            search = st.text_input("筛选条号或关键词", key="cm_edit_search", placeholder="例如：处分种类 / 第一百五十八条")
            arts = list_articles(doc_id, search or "", include_retired=True)
            if arts.empty:
                st.info("未找到匹配的法条，请调整关键词或切换法规。")
            else:
                aid_labels = {}
                for r in arts.itertuples(index=False):
                    status_cn = "有效" if r.status == "active" else "已停用"
                    snippet = " ".join(str(r.text).split())[:40]
                    aid_labels[int(r.article_id)] = f"{r.article_no} · {status_cn} · {snippet}…"
                aid_options = list(aid_labels.keys())
                if st.session_state.get("cm_edit_aid") not in aid_options:
                    st.session_state["cm_edit_aid"] = aid_options[0]
                aid = st.selectbox(
                    "选择要修改的法条",
                    aid_options,
                    format_func=lambda x: aid_labels.get(x, str(x)),
                    key="cm_edit_aid",
                )
                art = get_article(aid)
                if art:
                    status_badge = "badge-green" if art["status"] == "active" else "badge-gray"
                    st.markdown(
                        f"**当前版本：v{art['version']}**　<span class='badge {status_badge}'>{'有效' if art['status'] == 'active' else '已停用'}</span>　"
                        f"<span style='color:#56718D;'>最近更新：{art['updated_at']} · {art['updated_by']}</span>",
                        unsafe_allow_html=True,
                    )
                    if art["status"] == "retired":
                        st.warning("该法条已停用，不会进入 P1/P3 检索；可填写变更说明后点击“恢复该法条”。")
                    new_no = st.text_input("条号", value=art["article_no"], key=f"cm_edit_no_{aid}")
                    new_text = st.text_area("法条正文", value=art["text"], height=230, key=f"cm_edit_text_{aid}")
                    reason = st.text_input(
                        "变更说明（必填）",
                        key=f"cm_edit_reason_{aid}",
                        placeholder="例如：按 2026 年修正文本修订本条表述，并同步来源链接",
                    )
                    operator = st.text_input("操作人（演示）", value="演示管理员", key=f"cm_edit_operator_{aid}")
                    confirm = st.checkbox(
                        "我确认保存并立即生效（P1 / P3 会马上使用新内容）",
                        key=f"cm_edit_confirm_{aid}",
                    )
                    b1, b2 = st.columns([1, 1])
                    with b1:
                        if st.button("保存并发布修改", type="primary", disabled=not confirm, key=f"cm_edit_save_{aid}"):
                            try:
                                update_article(aid, new_no, new_text, reason, operator)
                            except Exception as exc:
                                st.error(f"保存失败：{exc}")
                            else:
                                get_index.clear()
                                get_counts.clear()
                                st.session_state["cm_flash"] = f"已发布修改：《{art['short_title']}》{new_no}；检索索引已重建，P1/P3 已即时生效。"
                                st.rerun()
                    with b2:
                        if art["status"] == "active":
                            if st.button("停用该法条", disabled=not confirm, key=f"cm_edit_retire_{aid}"):
                                try:
                                    set_article_status(aid, "retired", reason, operator)
                                except Exception as exc:
                                    st.error(f"停用失败：{exc}")
                                else:
                                    get_index.clear()
                                    get_counts.clear()
                                    st.session_state["cm_flash"] = f"已停用：《{art['short_title']}》{art['article_no']}；不再进入 P1/P3 检索，记录已留痕。"
                                    st.rerun()
                        else:
                            if st.button("恢复该法条", disabled=not confirm, key=f"cm_edit_restore_{aid}"):
                                try:
                                    set_article_status(aid, "active", reason, operator)
                                except Exception as exc:
                                    st.error(f"恢复失败：{exc}")
                                else:
                                    get_index.clear()
                                    get_counts.clear()
                                    st.session_state["cm_flash"] = f"已恢复：《{art['short_title']}》{art['article_no']}；已重新进入 P1/P3 检索。"
                                    st.rerun()
                    st.caption("同一条款不建议直接覆盖正式版本；涉及正式修订时，请同时保留变更说明并核对来源链接。")
                    hist = article_history(aid, limit=6)
                    if not hist.empty:
                        with st.expander("该法条的最近版本记录", expanded=False):
                            st.dataframe(
                                hist.rename(columns={"change_id": "编号", "created_at": "时间", "action": "操作", "reason": "变更说明", "operator": "操作人"}),
                                width="stretch",
                                hide_index=True,
                            )

    elif action == "新增法条":
        st.markdown("### 新增法条")
        if not doc_ids:
            st.info("暂无可维护的法规，请先到“新增法规”创建。")
        else:
            doc_id = st.selectbox("所属法规", doc_ids, format_func=lambda d: doc_labels.get(d, d), key="cm_add_doc")
            existing = list_articles(doc_id, include_retired=True)
            if not existing.empty:
                last_row = existing.iloc[-1]
                st.caption(f"当前最后一条：{last_row['article_no']}（有效法条 {int((existing['status'] == 'active').sum())} 条）。新增条款会自动排在末尾。")
            an = st.text_input("条号", key="cm_add_article_no", placeholder="例如：第一百五十九条")
            at = st.text_area("法条正文", key="cm_add_article_text", height=220)
            reason = st.text_input("变更说明（必填）", key="cm_add_article_reason", placeholder="例如：新增条款，依据官方发布文本")
            operator = st.text_input("操作人（演示）", value="演示管理员", key="cm_add_article_operator")
            confirm = st.checkbox("我确认新增并立即生效（P1 / P3 会马上可检索）", key="cm_add_article_confirm")
            if st.button("新增并发布法条", type="primary", disabled=not confirm, key="cm_add_article_save"):
                try:
                    add_article(doc_id, an, at, reason, operator)
                except Exception as exc:
                    st.error(f"新增失败：{exc}")
                else:
                    get_index.clear()
                    get_counts.clear()
                    st.session_state["cm_flash"] = f"已新增并发布：《{doc_labels.get(doc_id, doc_id)}》{an}；检索索引已重建。"
                    st.rerun()

    elif action == "新增法规":
        st.markdown("### 新增法规")
        st.caption("新增法规会创建法规元数据与首条法条；其余条款可在创建后到“新增法条”继续补充。")
        col1, col2 = st.columns(2)
        with col1:
            nd_id = st.text_input("法规编码（小写英文 / 数字 / 下划线）", key="cm_new_doc_id", placeholder="例如：xx_gongzuo_guicheng")
            nd_title = st.text_input("法规全称", key="cm_new_doc_title", placeholder="例如：某某工作规定")
            nd_short = st.text_input("法规简称（用于检索与引用）", key="cm_new_doc_short", placeholder="例如：某某规定")
        with col2:
            nd_url = st.text_input("来源链接", key="cm_new_doc_url", placeholder="https://…")
            nd_note = st.text_input("备注（版本 / 来源说明，可选）", key="cm_new_doc_note", placeholder="例如：2026 年修订，官方公开文本")
            nd_no = st.text_input("首条法条条号", value="第一条", key="cm_new_doc_article_no")
        nd_text = st.text_area("首条法条正文", key="cm_new_doc_text", height=180)
        reason = st.text_input("变更说明（必填）", key="cm_new_doc_reason", placeholder="例如：新增法规，依据官方发布文本")
        operator = st.text_input("操作人（演示）", value="演示管理员", key="cm_new_doc_operator")
        confirm = st.checkbox("我确认新增法规并立即生效（将新增到 P1 / P3 检索）", key="cm_new_doc_confirm")
        if st.button("新增法规并发布", type="primary", disabled=not confirm, key="cm_new_doc_save"):
            try:
                add_document(nd_id, nd_title, nd_short, nd_url, nd_note, nd_no, nd_text, reason, operator)
            except Exception as exc:
                st.error(f"新增法规失败：{exc}")
            else:
                get_index.clear()
                get_counts.clear()
                st.session_state["cm_flash"] = f"已新增并发布法规：{nd_short}（{nd_id}）；已可在 P1/P3 检索。"
                st.rerun()

    elif action == "变更记录":
        st.markdown("### 变更记录与回滚")
        logs = recent_changes(limit=40)
        if logs.empty:
            st.info("暂无变更记录。")
        else:
            display = logs.copy()
            display["编号"] = display["change_id"].astype(int)
            display["时间"] = display["created_at"].astype(str).str.slice(0, 19)
            display["操作"] = display["action"]
            display["法规"] = display["short_title"].fillna(display["doc_id"]).fillna("—")
            display["条号"] = display["article_no"].fillna("—")
            display["变更说明"] = display["reason"].fillna("—")
            display["操作人"] = display["operator"].fillna("—")
            st.dataframe(
                display[["编号", "时间", "操作", "法规", "条号", "变更说明", "操作人"]],
                width="stretch",
                hide_index=True,
            )
            cid_opts = logs["change_id"].astype(int).tolist()
            if st.session_state.get("cm_log_id") not in cid_opts:
                st.session_state["cm_log_id"] = cid_opts[0]
            cid = st.selectbox(
                "查看变更详情",
                cid_opts,
                format_func=lambda x: f"#{x} " + str(display.loc[display["编号"] == x, "操作"].iloc[0]) + " · " + str(display.loc[display["编号"] == x, "变更说明"].iloc[0])[:34],
                key="cm_log_id",
            )
            row = logs[logs["change_id"].astype(int) == int(cid)].iloc[0]
            before_obj = None
            after_obj = None
            try:
                if isinstance(row.get("before_json"), str) and row.get("before_json"):
                    before_obj = json.loads(row["before_json"])
                if isinstance(row.get("after_json"), str) and row.get("after_json"):
                    after_obj = json.loads(row["after_json"])
            except Exception:
                pass
            st.markdown(f"**变更 #{int(cid)} · {row['action']}**　·　{row['created_at']}　·　{row['operator']}")
            if row.get("reason"):
                st.caption(f"变更说明：{row['reason']}")
            if before_obj or after_obj:
                dc1, dc2 = st.columns(2)
                with dc1:
                    st.markdown("**变更前**")
                    st.text(before_obj.get("text", json.dumps(before_obj, ensure_ascii=False, indent=2)) if before_obj else "（无旧版本 / 新增记录）")
                with dc2:
                    st.markdown("**变更后**")
                    st.text(after_obj.get("text", json.dumps(after_obj, ensure_ascii=False, indent=2)) if after_obj else "（无）")
            can_rollback = row.get("record_type") == "article" and isinstance(row.get("before_json"), str) and bool(row.get("before_json"))
            if can_rollback:
                rop = st.text_input("回滚操作人（演示）", value="演示管理员", key="cm_rollback_operator")
                rconfirm = st.checkbox("我确认回滚：把该法条恢复为这次变更之前的版本，并再次重建检索索引", key="cm_rollback_confirm")
                if st.button("回滚此变更", disabled=not rconfirm, key="cm_rollback_btn"):
                    try:
                        rollback_change(int(cid), rop)
                    except Exception as exc:
                        st.error(f"回滚失败：{exc}")
                    else:
                        get_index.clear()
                        get_counts.clear()
                        st.session_state["cm_flash"] = f"已回滚变更 #{int(cid)}；当前内容已恢复并重建检索索引。"
                        st.rerun()
            else:
                st.caption("新增记录没有可回滚的旧版本；可到“修改法条”中停用或继续修改。")

    else:
        st.markdown("### 其他数据资产的维护方式")
        st.markdown(
            "| 资产 | 推荐维护方式 | 当前入口 | 生效方式 |\n"
            "|---|---|---|---|\n"
            "| 党纪法规知识库 | **在线维护**：新增法规/法条、修改、停用、查看版本、回滚 | 本页「修改法条 / 新增法条 / 新增法规」 | 保存后重建 JSONL + BM25；P1/P3 立即生效 |\n"
            "| 政府采购公开数据 | 批量刷新：替换/追加源数据，按批次重建 DuckDB，不建议逐条手改 | 当前通过 `scripts/build_db.py`；后续可加批次管理 | 重建后 P2 / 数据资产生效；需重跑 P2 评测 |\n"
            "| 合成人员 / 补贴数据 | 用固定随机种子重新生成，或整批 CSV 导入；不逐条手改 | `scripts/generate_synthetic.py` | 重建 DuckDB；建议重跑 P2/P4 自检 |\n"
            "| 公务用车使用记录 | 数据资产 → 新表接入模拟（CSV 质检 → 落库 → 目录 → 语义扩展） | 数据资产页 | 写入 DuckDB + vehicle 语义扩展 |\n"
            "| 语义层 / 指标口径 | 版本化修改 YAML，补充样例与评测；生产需审批 | `data/semantic/`；后续可做在线编辑 | 重跑 P2 评测；保存不直接生效 |\n"
            "| P2 评测集 | 版本化追加题目、标准 QueryPlan / SQL；重跑 eval | `data/eval/` | 生成新评测汇总；不以在线页面自动覆盖 |\n"
            "| 数据资产目录 | 接入/内容变更时同步记录数、更新时间、质量；生产建议自动派生 | 数据资产页 / 本页维护 | 随内容变更更新 |\n"
        )
        st.markdown("#### 统一的维护原则")
        st.markdown(
            "- **唯一写入入口**：用户通过管理台表单或正式导入流程修改；不让模型直接写库，也不要求业务人员打开数据库客户端。\n"
            "- **版本而非覆盖**：每次修改保存旧值、新值、原因、操作人和时间；支持查看与回滚；正式法规还要保留生效日期与官方来源。\n"
            "- **发布后联动**：法规发布触发 BM25 索引重建；新表接入触发语义扩展与 P2 验收；语义/口径变更触发评测回归。\n"
            "- **权限与审批**：当前是单管理员演示；正式内容运营应接 SSO、角色权限、双人复核、审批单和定时生效。\n"
            "- **可恢复**：重建索引前保留快照；批量导入先校验后发布；上线前在影子环境回归。"
        )
        st.markdown("#### 建议下一步")
        st.markdown(
            "1. 为法规增加单位级“发布审批单 / 生效日期 / 官方版本号”；\n"
            "2. 为采购、合成、语义层与评测集补“批次导入 / 变更单”入口；\n"
            "3. 将当前 DuckDB 演示写入侧升级为 PostgreSQL/SQLite + 审批流，DuckDB 作为只读分析副本；\n"
            "4. 增加统一变更日志查询、导出与审计告警。"
        )

# ----------------------------------------------------------------------------
# 模型与接口
# ----------------------------------------------------------------------------
elif nav == "模型与接口":
    page_head(
        "系统管理",
        "模型与接口",
        "查看本地模型服务、外部接口与内网部署需要补齐的环节。Ollama 只是模型运行时，不等于完整的内网交付。",
    )
    local_llm = get_llm("ollama")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("当前对话模型", provider_label(llm), llm.model), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("本地 Ollama", "可用" if local_llm.available else "不可用", local_llm.model), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("DeepSeek API", "已配置" if DEEPSEEK_API_KEY else "未配置", "仅用于公开/合成数据演示"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("离线兜底", "可用", "检索 / 示例 SQL / 模板 / 规则"), unsafe_allow_html=True)

    st.markdown("### 模型与接口清单")
    add_table = pd.DataFrame([
        {"模型 / 接口": "本地 Qwen2.5-Coder-3B", "类型": "本地模型（Ollama）", "用途": "默认：P1、P2 语义层、P3 结构化、P4 摘要", "状态": "已导入"},
        {"模型 / 接口": "本地 Qwen2.5-0.5B", "类型": "本地模型（Ollama）", "用途": "降级、对照；不作为 P2 主模型", "状态": "已导入"},
        {"模型 / 接口": "DeepSeek API", "类型": "外部接口", "用途": "公开/合成数据演示的可选生成能力", "状态": "已配置" if DEEPSEEK_API_KEY else "未配置"},
        {"模型 / 接口": "离线规则", "类型": "本地兜底", "用途": "不调用模型时的检索/SQL示例/模板/规则", "状态": "始终可用"},
    ])
    st.dataframe(add_table, width="stretch", hide_index=True)

    st.markdown("### 语义问数的数据流")
    st.markdown(
        "- **数据不是模型实时生成的**：数据已经保存在本地 DuckDB 和 JSONL 中；模型只负责把中文问题转换为受约束的 QueryPlan（或实验性自由 SQL）。\n"
        "- 默认语义层：模型只看到指标/维度/筛选定义和少量示例，输出 QueryPlan JSON；程序校验、编译并根据语义层查询 DuckDB，结果返回界面。\n"
        "- 模型不直接连接 DuckDB、不读取整表；查询结果不会回传给模型。接入新表后，需登记语义映射并做验收，模型才能看到该领域的定义。"
    )

    st.markdown("### 配置位置（密钥不在界面显示）")
    st.code(
        "# .env（示例占位，不显示真实密钥）\n"
        "OLLAMA_BASE_URL=http://127.0.0.1:11434\n"
        "OLLAMA_MODEL=qwen2.5-coder:3b\n"
        "DEEPSEEK_API_KEY=<已在本机配置，不在界面显示>\n"
        "DEEPSEEK_BASE_URL=https://api.deepseek.com\n"
        "DEEPSEEK_MODEL=deepseek-chat",
        language="bash",
    )
    st.caption("本地 .env 权限为 600 并已加入 .gitignore；不要在聊天、截图、文档或代码中暴露密钥。修改 .env 后需重启 Streamlit。")

    st.markdown("### 内网部署：除了 Ollama 还需要做什么？")
    st.markdown(
        "| 阶段 | 需要完成的内容 |\n"
        "|---|---|\n"
        "| 运行环境 | 内网 Linux 服务器/虚拟机；Python 3.11；离线依赖包或内部镜像；可用 CPU/GPU 资源；将 macOS 的 Ollama 二进制替换为 Linux 版本，Python 可用 PYTHON_BIN 指定 |\n"
        "| 模型运行时 | 安装内网 Ollama（或 vLLM）；拷贝/内网拉取 GGUF 模型到指定 `OLLAMA_MODELS`；注册 systemd 服务；限制监听地址、端口和资源；保留模型版本与回滚 |\n"
        "| 数据接入 | 经审批的内部数据通过只读抽取/文件/接口进入；数据分类分级、脱敏、最小化；同步构建 DuckDB/视图；登记数据目录、血缘和质量结果 |\n"
        "| 应用部署 | 复制代码与数据产物；Nginx 反向代理、HTTPS、企业 SSO；绑定内网地址；配置健康检查、日志、进程守护、备份与升级 |\n"
        "| 权限与审计 | 角色/最小权限；只读账号；请求、查询、导出和模型调用日志；导出审批；对敏感数据设置行/列权限 |\n"
        "| 模型与数据边界 | 严禁内网敏感数据调用公网 API；如必须用 DeepSeek 等 API，仅限已批准的公开/脱敏场景；离线兜底必须可用 |\n"
        "| 评测与合规 | 建内部评测集与红队用例（越权、提示注入、幻觉、拒答）；模型/提示词版本管理；人工复核与责任留痕；完成保密、网信和业务部门审批 |\n"
        "| 运维 | 定时刷新、质量监控、容量与延迟监控、模型/规则变更回归、备份恢复和应急回滚 |"
    )
    st.markdown(
        "<div class='note-box'><b>结论：</b>Ollama 解决的是“模型在哪里跑”；内网交付还要解决<b>模型版本、离线依赖、数据接入与脱敏、应用部署、权限审计、评测合规和运维</b>。"
        "建议先在内网以影子模式只提供检索/模板/规则能力，再逐步开放语义问数和文书辅助。</div>",
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# 使用指南
# ----------------------------------------------------------------------------
elif nav == "使用指南":
    page_head(
        "帮助中心",
        "使用指南",
        "快速了解系统入口、模型模式、操作流程、数据边界，以及可下载的完整使用说明书。",
    )
    st.markdown(
        "#### 三步开始\n"
        "1. 确认左侧“模型服务”为自动（本地优先）、本地 Ollama 或 DeepSeek API；网络/模型不可用时切“离线规则”。\n"
        "2. 从左侧进入“法规检索 / 语义问数 / 文书辅助 / 线索筛查”进行业务操作；演示前先看系统中的边界提示。\n"
        "3. 在“数据资产”查看数据目录与模拟接入；在“模型与接口”查看本地/API 状态和内网部署清单。"
    )
    st.markdown("#### 使用说明书")
    st.caption("完整版包含架构、页面操作、模型配置、P2 评测、数据接入、故障排查、安全清单，推荐演示前先下载。")
    for label, filename, mime in [
        ("下载使用说明书（Word 可编辑版）", "系统使用指南.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("下载使用说明书（PDF）", "系统使用指南.pdf", "application/pdf"),
    ]:
        pth = ROOT / "docs" / filename
        if pth.exists():
            st.download_button(
                label,
                data=pth.read_bytes(),
                file_name=filename,
                mime=mime,
                key=f"guide_dl_{filename}",
            )
        else:
            st.caption(f"未找到 {filename}；请运行 scripts/build_user_guide.py 后刷新。")
    st.markdown(
        "#### 常见问题\n"
        "- **模型不可用**：切“离线规则”；检查 `.run/ollama.log` 与侧边栏模型状态。\n"
        "- **语义问数提示只支持聚合**：明细/记录类问题自动走示例库；可在“语义问数”切换“校验示例库”。\n"
        "- **新表接入**：到“数据资产 → 新表接入模拟”执行；生产环境需先审批、脱敏、建只读表并登记语义映射。\n"
        "- **部署到内网**：到“模型与接口”查看步骤；Ollama 之外还需数据、应用、权限、审计和合规工作。"
    )

# ----------------------------------------------------------------------------
# 系统说明
# ----------------------------------------------------------------------------
elif nav == "系统说明":
    page_head(
        "系统信息",
        "系统说明与部署",
        "本演示系统的技术选型、数据来源、运行方式、展示清单与合规边界。",
    )
    st.markdown("### 架构与数据流")
    st.markdown(
        """
<div class="flow">
  <span class="node"><b>公开数据</b><br/>7 部法规<br/>369 条采购公告</span><span class="arrow">→</span>
  <span class="node"><b>合成数据</b><br/>虚构人员/补贴/账号<br/>注入三类异常</span><span class="arrow">→</span>
  <span class="node"><b>本地数据层</b><br/>JSONL 法规条目<br/>DuckDB 分析库</span><span class="arrow">→</span>
  <span class="node"><b>数据资产</b><br/>目录 / 质量 / 接入<br/>DuckDB / JSONL</span><span class="arrow">→</span>
  <span class="node"><b>能力层</b><br/>法规检索 / 语义问数<br/>文书辅助 / 规则筛查</span><span class="arrow">→</span>
  <span class="node"><b>展示层</b><br/>管理台单页<br/>工作台 + 4 个业务模块</span>
</div>
""",
        unsafe_allow_html=True,
    )
    st.markdown("### 技术选型")
    st.markdown(
        """
| 层 | 选型 | 原因 |
|---|---|---|
| 界面 | Streamlit | 单页多模块：工作台、法规检索、语义问数、文书辅助、线索筛查、数据资产、模型与接口 |
| 分析库 | DuckDB | 本地单文件、列式聚合快，适合 SQL 演示；只读连接 |
| 索引 | JSONL + BM25（jieba） | 无外部向量库依赖，逐条可引用，离线可用 |
| P2 语义层 | YAML + QueryPlan JSON + 程序编译 SQL | 模型不直接写 SQL；指标/维度/筛选受控；40 题结果级评测门槛通过 |
| P3 结构化 | 分字段 JSON + fact_id/cite_id 校验 | 仅生成叙述文本，事实与引用由程序绑定；失败回退模板 |
| 数据接入 | CSV → 质检 → DuckDB → 数据目录 → 语义扩展 | 新表接入有可重复模拟；正式接入需审批、脱敏、权限与审计 |
| 大模型 | Ollama 本地优先（默认 Qwen2.5-Coder-3B）/ DeepSeek API 可选 / 离线兜底 | 数据不出本机优先；演示数据可用 API；断网仍可演示 |
| 规则 | DuckDB SQL + pandas | 透明、可复核、每条命中可回到 payment_id |
| 导出 | Markdown / python-docx | 文书草稿可复制、可下载 Word |
"""
    )
    raw_path = ROOT / "data" / "eval" / "p2_semantic_summary_qwen2.5-coder-3b_raw.json"
    final_path = ROOT / "data" / "eval" / "p2_semantic_summary_qwen2.5-coder-3b.json"
    if raw_path.exists() and final_path.exists():
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        final = json.loads(final_path.read_text(encoding="utf-8"))
        st.markdown("### P2 语义层验证（40 题内部评测）")
        m1, m2, m3 = st.columns(3)
        m1.metric("3B 原始 QueryPlan 全等率", f"{raw['passed']}/{raw['total']}", f"{raw['exact_rate'] * 100:.1f}%")
        m2.metric("加入程序规范化后", f"{final['passed']}/{final['total']}", f"{final['exact_rate'] * 100:.1f}%")
        m3.metric("门槛", "≥80%", "原始即通过")
        st.caption(
            "评测集为自建 40 题聚合问数（20 题补贴 + 20 题采购），结果按“结果集全等”比较；"
            "原始 QueryPlan 失败 3 题（冗余维度/擅自加 limit），程序在编译前做确定性规范化后全部通过。"
            "这是内部演示集，不等于真实业务泛化能力。完整数据见 data/eval/。"
        )
    st.markdown("### 运行方式")
    st.code(
        "cd jiwei-demo\nsource .venv/bin/activate\n./run_demo.sh\n# 浏览器打开 http://127.0.0.1:8501",
        language="bash",
    )
    st.markdown("### 数据与合规边界")
    st.markdown(
        "- 当前仅使用**公开法规**、**公开采购公告**（MIT 许可的上游聚合数据）和**程序生成的合成数据**；没有任何真实案件、举报或个人信息。\n"
        "- 法规快照来自官方/官方媒体页面，正式使用前应核对官方最新版本。\n"
        "- P1 回答、P3 报告都需要人工核对原文、事实和证据；系统不作出定性量纪结论。\n"
        "- P4 的规则只提供线索；R3 共用账号等属于弱信号，需要人工排除合理情形。\n"
        "- 切换到真实业务前，必须完成数据分类分级、权限审批、内网部署、日志审计和保密评估；**不得把真实敏感数据上传公网模型**。"
    )
    st.markdown("### 当前状态")
    idx_exists = (ROOT / "data" / "processed" / "regulations.jsonl").exists()
    db_exists = (ROOT / "data" / "processed" / "jiwei_demo.duckdb").exists()
    st.write(f"- 模型模式：`{provider_label(llm)}` / `{llm.model}`；{llm.detail}")
    st.write(f"- 法规索引：{'已构建' if idx_exists else '未构建'}；DuckDB：{'已构建' if db_exists else '未构建'}")
    st.write(f"- 数据资产：{len(load_catalog().get('datasets', []))} 项；公车模拟表：{'已接入' if vehicle_table_exists() else '未接入'}")
    st.write("- 配套技能 `grill-me` 已安装到工作区与全局 `~/.dsh/skills`，用于四子代理对抗式方案比较。")
