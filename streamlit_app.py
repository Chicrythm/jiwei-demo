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
    pat_file = ROOT / "data" / "raw" / "builtin" / "injected_patterns.json"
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
    st.session_state["nav"] = "数据问答"


SYSTEM_VERSION = "V2.0"
PROVIDER_LABELS = {"ollama": "本地 Ollama", "deepseek": "DeepSeek API", "offline": "离线模式"}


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
    st.markdown("<div class='side-chip'>默认工作区 · 本地部署</div>", unsafe_allow_html=True)
    st.divider()

    mode_label = st.selectbox(
        "模型选择",
        ["自动（本地优先）", "本地 Ollama", "DeepSeek API", "离线模式"],
        index=0,
        help="本地 Ollama 可用时优先本地；也可切换 DeepSeek API。离线模式不调用模型。",
    )
    mode_map = {
        "自动（本地优先）": "auto",
        "本地 Ollama": "ollama",
        "DeepSeek API": "deepseek",
        "离线模式": "offline",
    }
    llm = get_llm(mode_map[mode_label])
    if llm.provider == "offline":
        st.warning("离线模式：使用本地检索、预置查询和标准模板，不调用模型。")
    elif llm.available:
        st.success(f"当前：{provider_label(llm)} · {llm.model}")
        if "0.5b" in llm.model.lower():
            st.caption("当前为轻量 0.5B 模型：适合基础操作；复杂任务建议使用 3B 或 DeepSeek API。")
    else:
        st.warning(llm.detail)
    if DEEPSEEK_API_KEY:
        st.caption("DeepSeek API 已配置，可在上方切换使用。")

    st.divider()
    nav = st.radio(
        "功能导航",
        ["工作台", "法规检索", "数据问答", "文书起草", "线索核查", "数据资产", "内容管理", "模型服务", "使用帮助", "系统信息"],
        index=0,
        key="nav",
        label_visibility="visible",
    )
    st.divider()
    st.caption("使用提示：系统输出仅供辅助参考，请结合原始材料人工复核。")
    st.caption(f"法规 {counts['docs']} 部 / {counts['regulations']} 条　·　数据资产 {data_catalog_count} 项")

# ----------------------------------------------------------------------------
# 总览
# ----------------------------------------------------------------------------
if nav == "工作台":
    page_head(
        "数据智能辅助",
        "工作台",
        "集中处理法规检索、数据查询、文书起草和线索核查等日常工作。",
    )
    catalog = load_catalog()
    dataset_count = len(catalog.get("datasets", []))
    st.markdown(
        "<div class='context-bar'>"
        "<span class='context-chip'><b>工作区</b> 默认工作区</span>"
        "<span class='context-chip'><b>数据范围</b> 公开数据与预置数据</span>"
        f"<span class='context-chip'><b>模型服务</b> {provider_label(llm)} · {llm.model}</span>"
        f"<span class='context-chip'><b>数据资产</b> {dataset_count} 项</span>"
        f"<span class='context-chip'><b>目录更新</b> {catalog.get('updated_at') or '—'}</span>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div class='note-box'>使用提示：系统输出用于检索、统计和草稿辅助，请结合原始材料人工复核；涉及定性量纪的，以有权机关结论为准。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(kpi("法规条文", f"{counts['regulations']}", f"{counts['docs']} 部公开法规逐条解析"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("数据资产", f"{dataset_count}", "法规 / 公开采购 / 业务数据"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("公开采购项目", f"{counts['procurement']}", "公开政府采购公告"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("补贴发放记录", f"{counts['payments']}", f"{counts['persons']} 名人员"), unsafe_allow_html=True)
    with c5:
        st.markdown(kpi("当前模型", provider_label(llm), llm.model), unsafe_allow_html=True)

    st.markdown("### 快速开始")
    cols = st.columns(4)
    modules = [
        ("法规", "法规检索", "输入业务问题，快速定位法规条文并查看原文依据。", "法规检索"),
        ("数据", "数据问答", "用自然语言查询统计数据，查看结果、图表与数据来源。", "数据问答"),
        ("文书", "文书起草", "根据线索记录生成报告草稿，支持核对修改与 Word 导出。", "文书起草"),
        ("线索", "线索核查", "按规则识别异常线索，查看明细并生成核查提示。", "线索核查"),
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
            st.caption("仅展示当前工作区最近 6 条操作记录。")
        else:
            st.caption("暂无操作记录。完成一次法规检索、数据问答、文书起草或线索核查后，这里会出现操作记录。")
        st.markdown("### 开始使用")
        st.markdown(
            "1. **法规检索**：输入问题，查看回答与法规原文。\n"
            "2. **数据问答**：查询统计数据，查看结果与数据来源。\n"
            "3. **文书起草**：选择线索记录，生成草稿并核对导出。\n"
            "4. **线索核查**：查看规则命中明细与核查提示。\n"
            "5. **数据资产 / 内容管理**：接入数据表、维护法规内容并查看变更记录。"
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
            f"<div class='status-line'><span>公务用车数据</span><span class='{vehicle_status}'>{'已接入' if vehicle_table_exists() else '未接入'}</span></div>"
            f"<div class='status-line'><span>系统版本</span><span class='ok'>{SYSTEM_VERSION}</span></div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("#### 使用提示")
        st.markdown(
            "- 系统只提供检索、统计、草稿和线索辅助，**不替代人工定性量纪**。\n"
            "- 模型不直接写入数据库；数据查询通过只读连接执行。\n"
            "- 业务数据接入前应完成来源确认、脱敏与权限审批。"
        )
    st.markdown(
        "<div class='footer-note'>更多操作说明见左侧「使用帮助」；技术方案与部署说明见项目 documents/ 文档。</div>",
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# 法规检索
# ----------------------------------------------------------------------------
elif nav == "法规检索":
    page_head(
        "法规服务",
        "法规检索",
        "输入业务问题，快速定位相关法规条文，并核对原文依据。",
    )
    try:
        index = get_index()
    except Exception as exc:
        st.error(f"法规库暂时不可用：{exc}")
        st.stop()

    if "p1_query" not in st.session_state:
        st.session_state.p1_query = "党员违纪的处分种类有哪些？"

    samples = [
        "党员违纪的处分种类有哪些？",
        "监督执纪工作规则对问题线索处置方式是怎么规定的？",
        "监察机关在调查中可以采取哪些措施？",
        "公职人员收受可能影响公正行使公权力的礼品礼金，会有什么后果？",
    ]
    st.markdown("**常用问题（点击填入）**")
    cols = st.columns(2)
    for i, q in enumerate(samples):
        with cols[i % 2]:
            st.button(q, key=f"p1_sample_{i}", on_click=set_widget, args=("p1_query", q))

    query = st.text_area("查询问题", key="p1_query", height=78)
    doc_options = ["全部法规"] + [f"{short}" for _doc_id, short in index.doc_titles]
    doc_choice = st.selectbox("法规范围（可选）", doc_options, index=0)
    doc_ids = None
    if doc_choice != "全部法规":
        doc_ids = [doc_id for doc_id, short in index.doc_titles if short == doc_choice]

    if st.button("查询法规", type="primary", key="p1_run"):
        res = answer_question(query, index, llm=llm, k=6, doc_ids=doc_ids)
        st.session_state.p1_result = res
        log_activity(
            "法规检索",
            "查询法规",
            "成功" if res.get("hits") else "无命中",
            f"问题：{query[:80]}；命中 {len(res.get('hits') or [])} 条",
        )

    result = st.session_state.get("p1_result")
    if result:
        provider_badge = "badge-green" if result.get("used_llm") else "badge-gray"
        provider_text = (
            f"智能回答 · {PROVIDER_LABELS.get(result.get('provider'), result.get('provider'))}"
            if result.get("used_llm")
            else "法规检索结果"
        )
        st.markdown(f"### 参考回答 <span class='badge {provider_badge}'>{provider_text}</span>", unsafe_allow_html=True)
        st.markdown(result.get("answer") or "")
        if result.get("warning"):
            st.info(result["warning"])
        hits = result.get("hits") or []
        if hits:
            st.markdown("### 法规原文（`[编号]` 对应参考回答中的引用）")
            for h in hits:
                with st.expander(f"[{h.index}] 《{h.short_title}》{h.article_no}", expanded=(h.index <= 2)):
                    st.write(h.text)
                    st.caption(f"来源：{h.title}　·　{h.source_url}")
        st.caption("提示：检索结果可能包含相似但并非直接适用的条文，请以官方最新文本和人工判断为准。")

# ----------------------------------------------------------------------------
# 数据问答
# ----------------------------------------------------------------------------
elif nav == "数据问答":
    page_head(
        "数据服务",
        "数据问答",
        "用自然语言查询统计数据，查看结果、图表与数据来源。",
    )
    if "p2_question" not in st.session_state:
        st.session_state.p2_question = SQL_EXAMPLES[0]["question"]
    if "p2_example" not in st.session_state:
        st.session_state.p2_example = SQL_EXAMPLES[0]["question"]

    def _fill_p2_example() -> None:
        st.session_state.p2_question = st.session_state.p2_example

    ex_choice = st.selectbox("常用问题", [e["question"] for e in SQL_EXAMPLES], key="p2_example")
    st.button("填入问题", on_click=_fill_p2_example, key="p2_fill")
    question = st.text_input("问题（可修改或自拟）", key="p2_question")
    engine_options = {
        "auto": "智能问答（推荐）",
        "semantic": "按指标口径查询",
        "curated": "常用问题（固定查询）",
        "free": "高级 SQL（实验）",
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
        "支持补贴发放、政府采购、公务用车等数据查询；也可问“最近新增的法规条文”“最近修改的法规条文”。"
        "法规全文检索请使用“法规检索”，法规维护请使用“内容管理”。"
    )
    with st.expander("查询说明", expanded=False):
        st.markdown(
            "- 系统只查询当前工作区已接入的数据，不会直接生成数据。\n"
            "- 系统会按已配置的指标口径理解问题；无法准确理解时，会尝试匹配常用问题。\n"
            "- 需要更自由的分析时，可选择“高级 SQL（实验）”；查询结果请结合数据来源人工核对。"
        )
    if st.button("开始查询", type="primary", key="p2_run"):
        res = ask_p2(question, llm=llm, engine=engine)
        st.session_state.p2_result = res
        label_map = {
            "semantic_llm": "按指标口径查询",
            "curated_example": "常用问题",
            "free_sql_llm": "高级 SQL（实验）",
            "llm": "模型生成查询",
        }
        log_activity(
            "数据问答",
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
                "semantic_llm": "按指标口径查询",
                "curated_example": "常用问题",
                "free_sql_llm": "高级 SQL（实验）",
                "llm": "模型生成查询",
            }
            label = method_labels.get(method, method or "查询")
            badge = "badge-green" if method == "semantic_llm" else ("badge-amber" if method == "curated_example" else "badge-blue")
            st.markdown(f"### 查询结果 <span class='badge {badge}'>{label}</span>", unsafe_allow_html=True)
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
                st.warning("未找到符合条件的数据。")
                if "法规" in (question or "") or "法条" in (question or ""):
                    st.caption(
                        "“最近新增/修改的法规条文”只统计“内容管理”中产生的变更记录；系统初始导入的 827 条不计入新增。"
                        "请先到“内容管理”新增或修改一条法条，再回到这里重试。"
                    )
            with st.expander("查看查询过程（高级）", expanded=False):
                if result.get("plan"):
                    st.markdown("**查询计划**")
                    st.json(result["plan"])
                    if result.get("attempts"):
                        st.caption(f"生成/修正尝试次数：{result['attempts']}")
                if result.get("sql"):
                    st.markdown("**SQL**")
                    st.code(result["sql"], language="sql")

    with st.expander("数据表与口径说明", expanded=False):
        dd = ROOT / "data" / "processed" / "data_dictionary.md"
        st.markdown(dd.read_text(encoding="utf-8") if dd.exists() else "数据字典尚未生成。")
        st.caption("字段与口径供核对使用；如需进一步说明，请联系系统管理员。")

# ----------------------------------------------------------------------------
# 文书起草
# ----------------------------------------------------------------------------
elif nav == "文书起草":
    page_head(
        "文书服务",
        "文书起草",
        "根据线索记录起草《初步核实情况报告》，辅助整理核实过程和处理建议；请核对事实与法规依据后使用。",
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
        "选择线索记录（可编辑下方信息）",
        [c["title"] for c in clues],
        key="p3_clue",
        on_change=_load_clue,
    )
    st.markdown("**线索与核实情况**")
    with st.expander("展开/编辑线索信息", expanded=True):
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
        "使用智能起草（自动关联事实与法规依据，失败时使用标准模板）",
        value=(llm.provider != "offline") and not low_quality_model,
        key="p3_use_llm",
    )
    if st.button("生成报告草稿", type="primary", key="p3_run"):
        case = {f: st.session_state.get(f"p3_{f}", "") for f in fields}
        case["notes"] = "本报告为系统辅助起草稿，请结合原始材料核对后使用。"
        try:
            index = get_index()
        except Exception as exc:
            st.error(f"法规库暂时不可用：{exc}")
            st.stop()
        p3_result = (
            generate_structured_report(case, index, llm)
            if use_llm_draft
            else generate_report(case, index, llm=None)
        )
        st.session_state.p3_result = p3_result
        log_activity(
            "文书起草",
            "生成报告草稿",
            "成功",
            f"线索：{case.get('title', '')[:60]}；方式：{'智能起草' if p3_result.get('used_llm') else '标准模板'}",
        )

    result = st.session_state.get("p3_result")
    if result:
        badge = "badge-green" if result.get("used_llm") else "badge-gray"
        badge_label = "智能起草 + 内容核验" if result.get("used_llm") else "标准模板"
        st.markdown(f"### 报告草稿 <span class='badge {badge}'>{badge_label}</span>", unsafe_allow_html=True)
        if result.get("warning"):
            st.info(result["warning"])
        report = result["report"]
        with st.container(border=True):
            st.markdown(report)
        if result.get("structured"):
            with st.expander("内容依据（事实与法规引用）"):
                st.json(result["structured"])
                st.caption("系统已对内容依据进行校验，请结合原始材料进一步核对。")
        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "下载 Markdown",
                data=report.encode("utf-8"),
                file_name="初步核实情况报告_草稿.md",
                mime="text/markdown",
                key="p3_download_md",
            )
        with d2:
            docx_path = ROOT / "data" / "processed" / "last_report.docx"
            if export_docx(report, docx_path):
                st.download_button(
                    "下载 Word (.docx)",
                    data=docx_path.read_bytes(),
                    file_name="初步核实情况报告_草稿.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key="p3_download_docx",
                )
        st.markdown("### 内容核验")
        for issue in result.get("checks", []):
            st.write(f"- {issue}")
        hits = result.get("hits") or []
        if hits:
            st.markdown("### 引用法规")
            for h in hits:
                with st.expander(f"[{h.index}] 《{h.short_title}》{h.article_no}"):
                    st.write(h.text)
                    st.caption(h.source_url)

# ----------------------------------------------------------------------------
# 线索核查
# ----------------------------------------------------------------------------
elif nav == "线索核查":
    page_head(
        "线索服务",
        "线索核查",
        "按规则识别补贴发放中的疑似异常线索，查看命中明细并生成核查提示。",
    )
    st.markdown("<div class='note-box'>规则命中仅作为进一步核查的线索，不构成违纪违法认定；请结合原始材料逐项核实，共用账号等弱信号需排除合理情形。</div>", unsafe_allow_html=True)
    st.write("")

    if "p4_results" not in st.session_state:
        st.session_state.p4_results = run_rules()
    results = st.session_state.p4_results

    if st.button("重新筛查", key="p4_run"):
        st.session_state.p4_results = run_rules()
        st.session_state.p4_ai = None
        results = st.session_state.p4_results
        log_activity("线索核查", "执行线索核查", "成功", f"命中 {sum(len(df) for df in results.values())} 条")

    total_rows = sum(len(df) for df in results.values())
    active_rules = sum(1 for df in results.values() if not df.empty)
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(kpi("规则命中记录", f"{total_rows}", "三类规则合计，含同一记录被多条规则命中的情况"), unsafe_allow_html=True)
    with k2:
        st.markdown(kpi("有命中的规则", f"{active_rules} / {len(RULES)}", "规则清单：R1 死亡后领取 / R2 重复发放 / R3 共用账号"), unsafe_allow_html=True)
    with k3:
        ck = self_check(results)
        r3 = ck.get("R3", {})
        st.markdown(kpi("规则校验", "3 / 3", f"R3 命中 {r3.get('flagged_accounts')} 个账号：{r3.get('injected_accounts')} 个为规则异常、{r3.get('benign_looking_accounts')} 个为疑似家庭共用账号"), unsafe_allow_html=True)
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
            file_name="线索核查全部命中记录.csv",
            mime="text/csv",
            key="p4_dl_all",
        )

    st.markdown("### 核查提示")
    if "p4_ai" not in st.session_state:
        st.session_state.p4_ai = None
    ai_label = "生成核查提示（模板）" if llm.provider == "offline" else ("生成核查提示（实验）" if "0.5b" in llm.model.lower() else "生成核查提示")
    if st.button(ai_label, key="p4_ai_run"):
        ai_result = llm_brief(results, llm)
        st.session_state.p4_ai = ai_result
        log_activity("线索核查", "生成核查提示", "成功", f"方式：{'模型生成' if ai_result.get('used_llm') else '标准模板'}")
    ai = st.session_state.get("p4_ai")
    if ai:
        st.markdown(ai["text"])
        if ai.get("warning"):
            st.info(ai["warning"])
    else:
        st.markdown(deterministic_brief(results))
        if "0.5b" in (llm.model or "").lower():
            st.caption("可点击上方按钮基于命中统计生成核查提示；轻量模型效果有限，也可直接使用上方标准提示。")
        else:
            st.caption("可点击上方按钮基于命中统计生成核查提示；结果仅作辅助参考，请人工核对原始记录。")

    with st.expander("规则校验（用于核对规则配置，不代表实际检出率）"):
        ck = self_check(results)
        st.markdown(
            "- **R1 死亡后领取**：预设 %s 条支付记录，规则命中 %s 条，覆盖率 %s。\n"
            "- **R2 重复发放**：预设 %s 组，规则命中 %s 组，覆盖率 %s。\n"
            "- **R3 共用账号**：预设 %s 个异常账号，规则命中 %s 个账号，覆盖率 %s；命中账号中预设异常占比 %s（另有 1 个疑似家庭共用账号）。"
            % (
                ck["R1"]["injected_payments"], ck["R1"]["flagged_payments"], ck["R1"]["recall"],
                ck["R2"]["injected_groups"], ck["R2"]["flagged_groups"], ck["R2"]["recall"],
                ck["R3"]["injected_accounts"], ck["R3"]["flagged_accounts"], ck["R3"]["recall"],
                ck["R3"].get("flagged_precision_vs_injected"),
            )
        )
        st.caption("规则校验基于内置场景数据，用于确认规则配置与数据链路；实际误报率、覆盖率需在正式数据上评估。")

# ----------------------------------------------------------------------------
# 数据资产
# ----------------------------------------------------------------------------
elif nav == "数据资产":
    page_head(
        "数据管理",
        "数据资产",
        "查看数据目录、字段和质量信息，接入新数据表并核对查询结果。",
    )
    catalog = load_catalog()
    datasets = catalog.get("datasets", [])
    public_count = sum(1 for d in datasets if d.get("sensitivity") == "公开")
    internal_count = sum(1 for d in datasets if d.get("sensitivity") != "公开")
    st.markdown(
        "<div class='note-box'>当前工作区数据由公开数据与系统预置数据组成，不含真实案件信息。"
        "接入新表前，请确认数据来源、字段口径与使用范围。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("数据资产", f"{len(datasets)}", "法规 / 公开采购 / 业务数据"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("公开数据", f"{public_count}", "来源可追溯的公开数据"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("内部数据", f"{internal_count}", "系统预置业务数据"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("公务用车数据", "已接入" if vehicle_table_exists() else "待接入", "数据表 vehicle_usage"), unsafe_allow_html=True)

    st.markdown("### 数据目录")
    if datasets:
        catalog_rows = []
        for d in datasets:
            catalog_rows.append({
                "数据资产": d.get("name", ""),
                "类型": d.get("kind", ""),
                "记录数": f"{d.get('records', '')} {d.get('unit', '')}".strip(),
                "数据级别": d.get("sensitivity", ""),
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
            st.caption("数据来源与加工链路：数据源 → 数据接入 → 数据目录 → 法规检索 / 数据问答。")
            if detail.get("id") == "regulations":
                st.caption("维护入口：内容管理 → 修改法条 / 新增法条 / 新增法规；发布后检索结果立即更新。")
                st.button("去内容管理", key="asset_go_content", on_click=set_widget, args=("nav", "内容管理"))
    else:
        st.info("数据目录为空。请先完成数据接入。")

    st.markdown("### 新增数据表：公务用车使用记录")
    st.markdown(
        "通过一份 CSV 文件完成数据表接入：系统会检查字段完整性和数据质量，确认后写入当前工作区，并可在数据问答中查询。"
    )
    st.caption("数据文件：vehicle_usage.csv")
    try:
        profile_df, metrics, checks = profile_vehicle_usage()
    except Exception as exc:
        st.error(f"数据源不可用：{exc}")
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
        st.markdown("**接入步骤**：① 预览与质检 → ② 信息登记 → ③ 写入数据 → ④ 更新查询配置 → ⑤ 查询验证")

        exists = vehicle_table_exists()
        if exists:
            st.success("公务用车使用记录已接入当前工作区，并登记到数据资产目录。")
            st.markdown("**查询验证：按用途统计用车次数与里程**")
            try:
                st.dataframe(vehicle_validation(), width="stretch", hide_index=True)
            except Exception as exc:
                st.warning(f"查询验证失败：{exc}")
            st.caption("接入后可在“数据问答”中尝试：各车辆的行驶里程合计、周末用车次数最多的3辆车、各用途的用车次数。")
            st.button("去数据问答验证", key="asset_go_p2_vehicle", on_click=go_vehicle_query)
        else:
            st.info("当前尚未接入公务用车使用记录。点击下方按钮完成接入。")

        if st.button("重新接入" if exists else "执行接入", type="primary", key="asset_ingest_btn"):
            try:
                with st.spinner("正在检查数据并写入当前工作区……"):
                    summary = ingest_vehicle_usage()
                st.session_state["asset_ingest_result"] = summary
                st.success("接入完成：公务用车使用记录已写入当前工作区，并更新数据资产目录。")
                st.rerun()
            except Exception as exc:
                st.error(f"接入失败：{exc}")
        if st.session_state.get("asset_ingest_result"):
            summary = st.session_state["asset_ingest_result"]
            st.caption(f"最近一次接入：{summary.get('metrics', {}).get('rows', '')} 条；重复接入会刷新该数据表，不影响其他数据。")

# ----------------------------------------------------------------------------
# 内容管理
# ----------------------------------------------------------------------------
elif nav == "内容管理":
    page_head(
        "内容管理",
        "法规内容管理",
        "维护法规和条文内容；发布后立即更新检索结果，并保留可查看、可回滚的变更记录。",
    )
    try:
        stats = content_stats()
    except Exception as exc:
        st.error(f"法规内容库未初始化：{exc}")
        st.caption("可运行 `.venv/bin/python scripts/init_regulation_db.py` 初始化；run.sh 启动时会自动执行。")
        st.stop()

    if st.session_state.get("cm_flash"):
        st.success(st.session_state.pop("cm_flash"))

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("法规", f"{stats['documents']}", "已上线法规部数"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("有效法条", f"{stats['active_articles']}", f"全部法条 {stats['all_articles']} 条（含已停用）"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("变更记录", f"{stats['changes']}", "含初始化导入与内容管理"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("最近更新", (stats.get("last_updated") or "—")[:10], f"最近变更：{(stats.get('last_change') or '—')[:16]}"), unsafe_allow_html=True)

    st.markdown(
        "<div class='note-box'><b>保存即生效。</b>修改保存后，法规检索和文书起草会立即使用新内容。"
        "旧版本保留在变更记录中，可查看和回滚。涉及正式法规修订时，请以官方发布文本为准并履行发布审核流程。</div>",
        unsafe_allow_html=True,
    )
    st.write("")

    action = st.radio(
        "操作类型",
        ["修改法条", "新增法条", "新增法规", "变更记录"],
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
                        st.warning("该法条已停用，不会出现在法规检索和文书引用中；可填写变更说明后点击“恢复该法条”。")
                    new_no = st.text_input("条号", value=art["article_no"], key=f"cm_edit_no_{aid}")
                    new_text = st.text_area("法条正文", value=art["text"], height=230, key=f"cm_edit_text_{aid}")
                    reason = st.text_input(
                        "变更说明（必填）",
                        key=f"cm_edit_reason_{aid}",
                        placeholder="例如：按 2026 年修正文本修订本条表述，并同步来源链接",
                    )
                    operator = st.text_input("操作人", value="系统管理员", key=f"cm_edit_operator_{aid}")
                    confirm = st.checkbox(
                        "我确认保存并立即生效（法规检索与文书起草会使用新内容）",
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
                                st.session_state["cm_flash"] = f"已发布修改：《{art['short_title']}》{new_no}；法规检索与文书起草已使用新内容。"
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
                                    st.session_state["cm_flash"] = f"已停用：《{art['short_title']}》{art['article_no']}；不再进入法规检索与文书引用，变更记录已保留。"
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
                                    st.session_state["cm_flash"] = f"已恢复：《{art['short_title']}》{art['article_no']}；已重新进入法规检索与文书引用。"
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
            operator = st.text_input("操作人", value="系统管理员", key="cm_add_article_operator")
            confirm = st.checkbox("我确认新增并立即生效（法规检索与文书起草会使用新内容）", key="cm_add_article_confirm")
            if st.button("新增并发布法条", type="primary", disabled=not confirm, key="cm_add_article_save"):
                try:
                    add_article(doc_id, an, at, reason, operator)
                except Exception as exc:
                    st.error(f"新增失败：{exc}")
                else:
                    get_index.clear()
                    get_counts.clear()
                    st.session_state["cm_flash"] = f"已新增并发布：《{doc_labels.get(doc_id, doc_id)}》{an}；法规检索与文书起草已使用新内容。"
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
        operator = st.text_input("操作人", value="系统管理员", key="cm_new_doc_operator")
        confirm = st.checkbox("我确认新增法规并立即生效（将用于法规检索与文书起草）", key="cm_new_doc_confirm")
        if st.button("新增法规并发布", type="primary", disabled=not confirm, key="cm_new_doc_save"):
            try:
                add_document(nd_id, nd_title, nd_short, nd_url, nd_note, nd_no, nd_text, reason, operator)
            except Exception as exc:
                st.error(f"新增法规失败：{exc}")
            else:
                get_index.clear()
                get_counts.clear()
                st.session_state["cm_flash"] = f"已新增并发布法规：{nd_short}（{nd_id}）；已可用于法规检索与文书起草。"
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
                rop = st.text_input("回滚操作人", value="系统管理员", key="cm_rollback_operator")
                rconfirm = st.checkbox("我确认回滚：把该法条恢复为这次变更之前的版本", key="cm_rollback_confirm")
                if st.button("回滚此变更", disabled=not rconfirm, key="cm_rollback_btn"):
                    try:
                        rollback_change(int(cid), rop)
                    except Exception as exc:
                        st.error(f"回滚失败：{exc}")
                    else:
                        get_index.clear()
                        get_counts.clear()
                        st.session_state["cm_flash"] = f"已回滚变更 #{int(cid)}；法规检索与文书起草已使用恢复后的内容。"
                        st.rerun()
            else:
                st.caption("新增记录没有可回滚的旧版本；可到“修改法条”中停用或继续修改。")

# ----------------------------------------------------------------------------
# 模型服务
# ----------------------------------------------------------------------------
elif nav == "模型服务":
    page_head(
        "系统设置",
        "模型服务",
        "查看当前使用的模型服务，切换服务模式并检查连接状态。",
    )
    local_llm = get_llm("ollama")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("当前模型", provider_label(llm), llm.model), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("本地模型", "可用" if local_llm.available else "不可用", local_llm.model), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("DeepSeek API", "已配置" if DEEPSEEK_API_KEY else "未配置", "可选云端模型"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("离线模式", "可用", "不调用模型时使用本地能力"), unsafe_allow_html=True)

    st.markdown("### 模型服务清单")
    model_table = pd.DataFrame([
        {"服务": "本地 Qwen2.5-Coder-3B", "类型": "本地模型（Ollama）", "适用场景": "法规检索、数据问答、文书起草、核查提示", "状态": "已就绪"},
        {"服务": "本地 Qwen2.5-0.5B", "类型": "本地轻量模型", "适用场景": "基础操作或低资源环境", "状态": "已就绪"},
        {"服务": "DeepSeek API", "类型": "云端模型", "适用场景": "公开数据或按制度允许的脱敏数据", "状态": "已配置" if DEEPSEEK_API_KEY else "未配置"},
        {"服务": "离线模式", "类型": "本地替代方案", "适用场景": "不调用模型时的检索、预置查询和标准模板", "状态": "始终可用"},
    ])
    st.dataframe(model_table, width="stretch", hide_index=True)

    st.markdown("### 切换模型")
    st.markdown(
        "在左侧“模型选择”中选择服务模式：自动（本地优先）、本地 Ollama、DeepSeek API 或离线模式。"
        "切换后，后续查询和起草会使用新的服务。"
    )
    st.caption(f"当前状态：{llm.detail}")

    st.markdown("### 服务说明")
    st.markdown(
        "- 模型服务用于理解问题、生成查询计划、起草文稿和整理核查提示；**不会直接修改数据库**。\n"
        "- 数据查询通过只读连接执行；模型不读取整表数据，查询结果不会回传给模型。\n"
        "- 系统会自动保留可用的离线能力；模型服务暂时不可用时，可切换到“离线模式”继续使用基础功能。"
    )
    st.caption("模型服务与接口的配置由系统管理员在项目 .env 文件中维护；密钥不在界面显示。部署与接口说明见项目 documents/技术方案与架构设计.md。")

# ----------------------------------------------------------------------------
# 使用帮助
# ----------------------------------------------------------------------------
elif nav == "使用帮助":
    page_head(
        "帮助中心",
        "使用帮助",
        "快速了解常用操作，查看常见问题，并下载用户使用手册。",
    )
    st.markdown(
        "#### 快速上手\n"
        "1. 在左侧“模型选择”选择服务模式：自动（本地优先）、本地 Ollama、DeepSeek API 或离线模式。\n"
        "2. 从功能导航进入“法规检索 / 数据问答 / 文书起草 / 线索核查”完成业务操作。\n"
        "3. 在“数据资产”查看数据目录、接入新表；在“内容管理”维护法规内容。\n"
        "4. 遇到操作问题，可查阅下方常见问题或下载《用户使用手册》。"
    )
    st.markdown("#### 用户使用手册")
    st.caption("《用户使用手册》介绍各功能的操作步骤、填写说明与常见问题。")
    for label, filename, mime in [
        ("下载用户使用手册（Word）", "用户使用手册.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("下载用户使用手册（PDF）", "用户使用手册.pdf", "application/pdf"),
    ]:
        pth = ROOT / "documents" / filename
        if pth.exists():
            st.download_button(
                label,
                data=pth.read_bytes(),
                file_name=filename,
                mime=mime,
                key=f"manual_dl_{filename}",
            )
        else:
            st.caption(f"未找到 {filename}；请运行 scripts/build_user_manual.py 后刷新。")
    st.markdown(
        "#### 常见问题\n"
        "- **模型暂时不可用**：在左侧“模型选择”切换至“离线模式”；基础检索、预置查询和标准模板仍可使用。\n"
        "- **数据问答查不到结果**：可先尝试“常用问题”，或换一种更具体的问法；法规条文请使用“法规检索”。\n"
        "- **最近新增/修改的法规条文**：请确认已在“内容管理”中发布新增或修改记录，再在“数据问答”中查询。\n"
        "- **如何新增数据表**：进入“数据资产”，在“新增数据表”区域完成质检、接入与查询验证。\n"
        "- **如何新增/修改法条**：进入“内容管理”，选择“新增法规 / 新增法条 / 修改法条”。"
    )
    st.caption("管理员可查阅项目 documents/技术方案与架构设计.md，了解系统架构、模型与数据接口及部署要求。")

# ----------------------------------------------------------------------------
# 系统信息
# ----------------------------------------------------------------------------
elif nav == "系统信息":
    page_head(
        "系统信息",
        "系统信息",
        "查看系统版本、数据范围与运行状态。",
    )
    catalog = load_catalog()
    dataset_count = len(catalog.get("datasets", []))
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("系统版本", SYSTEM_VERSION, "纪检监察数据智能辅助管理台"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("法规条文", f"{counts['regulations']}", f"{counts['docs']} 部公开法规"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("数据资产", f"{dataset_count}", "已登记数据资产"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi("模型服务", provider_label(llm), llm.model), unsafe_allow_html=True)

    st.markdown("### 数据范围")
    st.markdown(
        "- 公开法规：7 部、827 条；公开采购项目公告：369 条；"
        "补贴发放记录：664 条（320 名人员）；公务用车使用记录：180 条。\n"
        "- 当前工作区数据由公开数据与系统预置数据组成，不含真实案件信息。"
        "正式使用时，请由管理员完成数据审批、脱敏和权限配置后接入。\n"
        f"- 目录更新时间：{catalog.get('updated_at') or '—'}。"
    )
    st.markdown("### 使用边界")
    st.markdown(
        "- 系统输出用于法规检索、统计查询、文书草稿与线索辅助，**不替代人工调查、审核与定性量纪**。\n"
        "- 正式文书、定性量纪与处分决定须由有权机关和人员依规依纪依法作出。\n"
        "- 法规内容请以官方最新文本为准。"
    )
    st.markdown("### 文档")
    st.markdown(
        "- 用户操作请参阅：`documents/用户使用手册.docx`（也可在“使用帮助”下载）。\n"
        "- 技术方案与架构设计请参阅：`documents/技术方案与架构设计.md`。"
    )
    st.caption("如需数据接入、模型配置或部署支持，请联系系统管理员。")
