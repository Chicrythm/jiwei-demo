"""纪检监察数据智能辅助管理台 —— Streamlit 单页入口。

运行：
  cd jiwei-demo
  source .venv/bin/activate
  streamlit run streamlit_app.py
"""
from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.activity import log_activity, recent_activities  # noqa: E402
from app.anomaly import deterministic_brief, llm_brief, rule_stats, run_rules  # noqa: E402
from app.catalog import load_catalog  # noqa: E402
from app.docgen import export_docx, generate_report, load_clues  # noqa: E402
from app.docgen_structured import generate_structured_report  # noqa: E402
from app.ingest import ingest_vehicle_usage, profile_vehicle_usage, vehicle_table_exists, vehicle_validation  # noqa: E402
from app.llm import DEEPSEEK_API_KEY, LLMClient, probe_connection  # noqa: E402
from app.live_schema import load_live_schema  # noqa: E402
from app.p2_service import ask_p2, recommended_engine  # noqa: E402
from app.rag import RegulationIndex, answer_question  # noqa: E402
from app.rule_admin import (  # noqa: E402
    RISK_LEVELS,
    audit_counts,
    create_rule,
    list_rules,
    recent_rule_changes,
    rule_signature,
    rule_tables,
    set_rule_enabled,
    suggest_rule_sql,
    update_rule,
    validate_rule_sql,
)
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
  --ink: #102A43;
  --muted: #4F6B87;
  --subtle: #6B829B;
  --line: #C9D9EB;
  --hairline: #DCE8F5;
  --surface: #ffffff;
  --bg: #F2F6FB;
  --blue: #005BAC;
  --blue-ink: #004A99;
  --blue-deep: #00306B;
  --blue-bright: #0066CC;
  --blue-soft: #EAF3FC;
  --green: #18794E;
  --amber: #8A5A00;
  --red: #C0392B;
}
html, body, [class*="css"] {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}
.stApp, [data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1100px 520px at 92% -12%, rgba(0,102,204,.10), transparent 60%),
    radial-gradient(900px 500px at 0% 20%, rgba(0,87,181,.05), transparent 55%),
    linear-gradient(180deg, #FFFFFF 0%, var(--bg) 42%, #EDF4FC 100%);
  color: var(--ink);
}
[data-testid="stHeader"] { display: none !important; }
[data-testid="stToolbar"], [data-testid="stStatusWidget"], footer { display: none !important; }
.stAppDeployButton, [data-testid="stAppDeployButton"] { display: none !important; }
.block-container { padding-top: 2.6rem; padding-bottom: 4rem; max-width: 1280px; }
.stMainBlockContainer { animation: page-in .28s ease both; }
@keyframes page-in { from { opacity: .35; transform: translateY(4px); } to { opacity: 1; transform: none; } }

h1, h2, h3, h4 {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
  color: var(--blue-deep);
  font-weight: 700;
  letter-spacing: -0.025em;
}
a { color: var(--blue-ink); }
[data-testid="stMarkdownContainer"] a, [data-testid="stCaptionContainer"] a, .stMarkdown a { color: var(--blue-ink) !important; text-decoration: none; }
[data-testid="stMarkdownContainer"] a:hover, .stMarkdown a:hover { text-decoration: underline; }
.stMarkdown h2 { font-size: 1.72rem; margin-top: 2.05rem; margin-bottom: .7rem; letter-spacing: -.03em; }
.stMarkdown h3 { font-size: 1.36rem; margin-top: 1.9rem; margin-bottom: .65rem; letter-spacing: -.025em; }
.stMarkdown h4 { font-size: 1.05rem; margin-top: 1.25rem; }
.stMarkdown p, .stMarkdown li { color: #29445E; line-height: 1.7; }
[data-testid="stCaptionContainer"] { color: var(--subtle); }
[data-testid="stCaptionContainer"] p { font-size: .82rem; color: var(--subtle); }
label, [data-testid="stWidgetLabel"] { color: #29445E; }
[data-testid="stWidgetLabel"] p { font-size: .84rem !important; font-weight: 600; color: #29445E !important; }
.stTooltipIcon button { color: var(--subtle); }

/* Sidebar — frosted, light, roomy */
[data-testid="stSidebar"] {
  background: #FFFFFF;
  border-top: 4px solid var(--blue);
  border-right: 1px solid var(--hairline);
  box-shadow: 8px 0 26px rgba(0,47,108,.04);
}
[data-testid="stSidebar"] > div:first-child { background: transparent; }
[data-testid="stSidebar"] .block-container { padding-top: 1.35rem; padding-left: 1.25rem; padding-right: 1.25rem; }
[data-testid="stSidebar"] hr { border-color: var(--hairline); margin: 1.1rem 0; }
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] li { color: var(--ink); }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: var(--subtle); }
.side-brand { font-size: 1.34rem; color: var(--blue-deep); font-weight: 700; line-height: 1.28; letter-spacing: -.035em; }
.side-sub { font-size: .72rem; color: #577CA4; letter-spacing: .035em; margin-top: 5px; }
.side-chip {
  display: inline-block;
  margin-top: 11px;
  padding: 5px 11px;
  border-radius: 999px;
  background: #EAF3FF;
  border: 1px solid #C9DDF2;
  color: #174B8A;
  font-size: .7rem;
  font-weight: 600;
}
.side-status {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  background: #F7FAFE;
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 10px 12px;
  color: #3a3a3c;
  font-size: .8rem;
  line-height: 1.45;
}
.side-status .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--green); flex: 0 0 7px; }
.side-status.warn .dot { background: #c28a19; }
.side-status .model { color: #5E7892; font-size: .7rem; margin-left: auto; }

/* Sidebar navigation as quiet pill list */
[data-testid="stSidebar"] [data-testid="stRadioGroup"] { gap: 3px !important; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] {
  width: 100%;
  margin: 0;
  padding: 8px 11px;
  border-radius: 11px;
  cursor: pointer;
  transition: background .16s ease, color .16s ease;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover { background: #F0F6FD; }
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] { background: #E7F1FD; box-shadow: inset 3px 0 0 var(--blue); }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child { display: none !important; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
  font-size: .92rem !important;
  color: #29445E !important;
  font-weight: 500;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] [data-testid="stMarkdownContainer"] p { color: #004A99 !important; font-weight: 650; }
[data-testid="stSidebar"] [data-testid="stSelectbox"] input { font-weight: 500; }

/* Inputs */
[data-baseweb="input"] > div, [data-baseweb="textarea"] > div, [data-baseweb="select"] > div {
  background: var(--surface) !important;
  border-color: var(--line) !important;
  color: var(--ink) !important;
  border-radius: 12px !important;
}
[data-testid="stSelectbox"] .react-aria-ComboBox > div {
  border-radius: 12px !important;
  border-color: var(--line) !important;
  background: var(--surface) !important;
}
input, textarea, [data-testid="stTextInputField"] { color: var(--ink) !important; }
input::placeholder, textarea::placeholder { color: #90A7BF !important; }
[data-testid="stTextInputRootElement"]:focus-within, .react-aria-ComboBox:focus-within > div { border-color: var(--blue) !important; box-shadow: 0 0 0 3px rgba(0,91,172,.12) !important; }

/* Buttons — Apple-like pills */
.stButton > button, .stDownloadButton > button {
  border-radius: 980px !important;
  font-weight: 500 !important;
  min-height: 2.3rem;
  padding: .38rem 1.05rem !important;
  transition: background .16s ease, border-color .16s ease, color .16s ease, transform .1s ease;
  box-shadow: none !important;
}
.stButton > button:active, .stDownloadButton > button:active { transform: scale(.985); }
.stButton > button[kind="secondary"], .stDownloadButton > button {
  background: rgba(255,255,255,.9) !important;
  color: var(--blue-ink) !important;
  border: 1px solid #B9D1EB !important;
}
.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover {
  background: #F3F8FE !important;
  border-color: var(--blue) !important;
  color: var(--blue-deep) !important;
}
.stButton > button[kind="primary"] {
  background: linear-gradient(180deg, #0A62B8 0%, #00509A 100%) !important;
  color: #ffffff !important;
  border: 1px solid #00509A !important;
}
.stButton > button[kind="primary"]:hover { background: linear-gradient(180deg, #0755A2 0%, #003F82 100%) !important; border-color: #003F82 !important; color: #fff !important; }
.stButton > button[kind="primary"] { box-shadow: 0 4px 12px rgba(0,87,181,.18) !important; }
.stButton > button * , .stDownloadButton > button * { color: inherit !important; }
.stButton > button[kind="tertiary"] { background: transparent !important; border: 0 !important; color: var(--blue-ink) !important; padding-left: .5rem !important; padding-right: .5rem !important; }
.stButton > button[kind="tertiary"] * { color: var(--blue-ink) !important; }

/* Expanders & tabs */
[data-testid="stExpander"] { border: 1px solid var(--hairline) !important; border-radius: 16px !important; background: var(--surface) !important; overflow: hidden; }
[data-testid="stExpander"] details { border: 0 !important; background: transparent !important; }
[data-testid="stExpander"] summary { padding: .72rem 1rem !important; font-weight: 500 !important; }
[data-testid="stExpander"] summary p { font-size: .9rem !important; font-weight: 600 !important; color: var(--ink) !important; }
[data-testid="stExpander"] summary:hover { background: #F6FAFE; }
[data-testid="stExpanderDetails"] { padding: .2rem 1rem .9rem !important; }
.stTabs [data-baseweb="tab-list"] { gap: 1.3rem; border-bottom: 1px solid var(--hairline); }
.stTabs [data-baseweb="tab"] { padding: 0 0 .55rem; color: var(--muted); font-weight: 500; }
.stTabs [aria-selected="true"] { color: var(--blue-ink) !important; font-weight: 650; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--blue); height: 2px; }

/* Alerts / metrics / dataframes */
[data-testid="stAlert"] { border-radius: 16px !important; border: 1px solid var(--line) !important; background: #F4F9FF !important; }
[data-testid="stAlertContainer"] { background: transparent !important; border-radius: 14px; }
[data-testid="stAlertContentInfo"], [data-testid="stAlertContentWarning"], [data-testid="stAlertContentSuccess"] { color: #29445E !important; }
[data-testid="stMetric"] { background: transparent; border: 0; border-radius: 0; padding: 0; }
[data-testid="stMetricLabel"] p { color: var(--muted) !important; font-size: .8rem !important; }
[data-testid="stMetricValue"] { color: var(--ink) !important; font-weight: 650 !important; letter-spacing: -.02em; }
[data-testid="stDataFrame"] { border: 1px solid var(--line) !important; border-radius: 14px !important; overflow: hidden; background: var(--surface); }
[data-testid="stDataFrame"] * { font-size: .84rem; }
[data-testid="stCodeBlock"] { border-radius: 14px !important; overflow: hidden; }

/* Page hero — no plaque, just air and typography */
.page-head {
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(700px 260px at 92% -30%, rgba(255,255,255,.14), transparent 65%),
    linear-gradient(118deg, #00306B 0%, #005BAC 55%, #0A6BCB 100%);
  color: #FFFFFF;
  padding: 26px 30px 24px;
  border-radius: 24px;
  margin: 0 0 22px;
  border: 1px solid rgba(255,255,255,.14);
  box-shadow: 0 14px 34px rgba(0,48,107,.18);
}
.page-head::after {
  content: "";
  display: block;
  position: absolute;
  right: -80px;
  top: -130px;
  width: 330px;
  height: 330px;
  border-radius: 50%;
  border: 1px solid rgba(255,255,255,.16);
  box-shadow: 0 0 0 40px rgba(255,255,255,.04), 0 0 0 80px rgba(255,255,255,.03);
}
.page-head .kicker { font-size: .76rem; letter-spacing: .055em; color: #BFD9F7; font-weight: 650; }
.page-head h1 { color: #FFFFFF !important; font-size: clamp(2.15rem, 3vw, 2.9rem); font-weight: 700; letter-spacing: -.035em; line-height: 1.1; margin: .42rem 0 .45rem; }
.page-head p { color: #E6F1FF !important; font-size: 1rem; line-height: 1.55; margin: 0; max-width: 780px; }

/* Cards */
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-top: 3px solid var(--blue);
  border-radius: 20px;
  padding: 22px 22px 20px;
  min-height: 195px;
  box-shadow: 0 6px 18px rgba(0,47,108,.05);
}
.card h3 { margin: 0 0 7px; font-size: 1.32rem; color: #0B2D52; letter-spacing: -.03em; }
.card p { color: #334E68; font-size: .9rem; line-height: 1.65; margin: 0; }
.card .module-tag { font-size: .72rem; font-weight: 600; color: var(--blue); letter-spacing: .03em; }
.kpi {
  background: linear-gradient(180deg, #FFFFFF 0%, #F8FBFF 100%);
  border: 1px solid var(--line);
  border-left: 4px solid var(--blue);
  border-radius: 14px;
  padding: 17px 20px 16px;
  box-shadow: 0 4px 14px rgba(0,47,108,.04);
}
.kpi .label { color: #496784; font-size: .8rem; }
.kpi .value { font-size: 2.1rem; font-weight: 650; color: #003B73; letter-spacing: -.045em; line-height: 1.2; margin: 3px 0 1px; }
.kpi.compact .value { font-size: 1.5rem; letter-spacing: -.025em; line-height: 1.35; }
.kpi .note { color: #5E7892; font-size: .74rem; }
.context-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 16px; }
.context-chip {
  background: #FFFFFF;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 6px 12px;
  color: #173A5E;
  font-size: .78rem;
  box-shadow: 0 2px 7px rgba(0,47,108,.04);
}
.context-chip b { color: var(--blue); font-weight: 600; }
.status-panel {
  background: var(--surface);
  border: 1px solid var(--line);
  border-left: 4px solid var(--blue);
  border-radius: 12px;
  padding: 15px 18px;
  color: #173A5E;
  font-size: .86rem;
  line-height: 1.65;
  box-shadow: 0 4px 14px rgba(0,47,108,.04);
}
.status-panel b { color: var(--blue-deep); }
.status-line { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px dashed #E3EDF8; }
.status-line:last-child { border-bottom: 0; }
.status-line .ok { color: var(--green); font-weight: 600; }
.status-line .warn { color: var(--amber); font-weight: 600; }
.note-box {
  background: #EAF3FF;
  border: 1px solid #BFD5EF;
  border-left: 4px solid var(--blue);
  border-radius: 12px;
  padding: 12px 15px;
  color: #163A5F !important;
  font-size: .83rem;
  line-height: 1.65;
}
.note-box b { color: #0B3766; }
.flow { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin: 8px 0 18px; }
.flow .node { background:var(--surface); border:1px solid #C9DDF2; border-radius:10px; padding:9px 12px; font-size:.78rem; color:#173A5E; box-shadow:0 2px 7px rgba(0,47,108,.04); }
.flow .arrow { color:var(--blue-ink); font-weight:700; }
.footer-note { color: var(--subtle); font-size:.76rem; line-height:1.55; margin-top:14px; }

/* Badges — quiet tints */
.badge { display:inline-block; padding:3px 10px; border-radius:999px; font-size:.74rem; font-weight:600; border:0; }
.badge-red { background:#fdeceb; color:#b42318; }
.badge-green { background:#eaf6ee; color:#17683a; }
.badge-blue { background:#eaf4ff; color:#0060c7; }
.badge-amber { background:#fff4d9; color:#8a5a00; }
.badge-gray { background:#f0f0f3; color:#5b5b60; }

/* Global top-right menu */
.st-key-global_more { position: fixed !important; top: 1.13rem !important; right: 2.1rem !important; left: auto !important; width: fit-content !important; min-width: 0 !important; max-width: none !important; z-index: 1000; }
.st-key-global_more > div { width: auto !important; }
.st-key-global_more [data-testid="stPopoverButton"] {
  background: rgba(255,255,255,.92) !important;
  backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  border: 1px solid rgba(0,48,107,.14) !important;
  border-radius: 999px !important;
  color: var(--blue-deep) !important;
  min-height: 2.1rem !important;
  padding: .28rem .8rem !important;
  box-shadow: 0 4px 14px rgba(0,47,108,.08);
  font-size: .82rem !important;
  font-weight: 500 !important;
}
.st-key-global_more [data-testid="stPopoverButton"]:hover { background: #F7FAFE !important; border-color: rgba(0,48,107,.26) !important; }
.st-key-global_more [data-testid="stPopoverButton"] * { color: var(--blue-deep) !important; }
.menu-caption { font-size: .7rem; color: var(--subtle); letter-spacing: .04em; padding: 2px 2px 6px; }
[data-testid="stPopoverBody"] [data-testid="stButton"] button,
[data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button {
  width: 100%;
  justify-content: flex-start !important;
  text-align: left;
  background: transparent !important;
  border: 0 !important;
  border-radius: 10px !important;
  color: var(--ink) !important;
  font-size: .88rem !important;
  font-weight: 500 !important;
  padding: .48rem .7rem !important;
  min-height: 2.1rem !important;
  box-shadow: none !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] button:hover,
[data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button:hover { background: #EEF5FD !important; }
[data-testid="stPopoverBody"] button p { text-align: left; }
[data-testid="stPopoverBody"] [data-testid="stButton"] button > div,
[data-testid="stPopoverBody"] [data-testid="stDownloadButton"] button > div { justify-content: flex-start !important; width: 100%; }
[data-testid="stPopoverBody"] { border-radius: 18px !important; overflow: hidden; box-shadow: 0 16px 48px rgba(0,47,108,.16) !important; padding: 8px !important; background: #ffffff !important; }

/* Loading */
@keyframes loading-spin { to { transform: rotate(360deg); } }
@keyframes loading-shimmer { 0% { background-position: -420px 0; } 100% { background-position: 420px 0; } }
.loading-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 19px 22px;
  margin: 12px 0;
}
.loading-ring {
  width: 22px; height: 22px; flex: 0 0 22px;
  border-radius: 50%;
  border: 2.5px solid #D6E4F2;
  border-top-color: var(--blue);
  animation: loading-spin .75s linear infinite;
  margin-top: 1px;
}
.loading-copy { flex: 1; min-width: 0; }
.loading-title { color: var(--blue-deep); font-size: .9rem; font-weight: 600; margin-bottom: 11px; }
.loading-sub { color: var(--subtle); font-size: .76rem; margin-top: 9px; }
.skeleton-line {
  height: 9px; border-radius: 6px; margin-bottom: 7px;
  background: linear-gradient(90deg, #EDF4FC 25%, #E2EEFA 37%, #EDF4FC 63%);
  background-size: 420px 100%;
  animation: loading-shimmer 1.45s ease-in-out infinite;
}
.skeleton-line.w1 { width: 82%; }
.skeleton-line.w2 { width: 64%; }
.skeleton-line.w3 { width: 42%; }
[data-testid="stSpinner"] {
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-radius: 16px;
  padding: 14px 18px;
  color: var(--muted);
  font-size: .86rem;
}
[data-testid="stSpinner"] svg { color: var(--blue); }

/* Feedback notices — calm BOCOM blue-white with semantic accents */
.notice {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 13px 16px;
  margin: 12px 0;
  border: 1px solid var(--hairline);
  border-radius: 16px;
  background: var(--surface);
}
.notice-icon {
  width: 22px; height: 22px; flex: 0 0 22px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%;
  font-size: .78rem; font-weight: 700; line-height: 1;
  color: #fff; margin-top: 1px;
}
.notice-body { flex: 1; min-width: 0; }
.notice-title { font-size: .9rem; font-weight: 650; color: var(--ink); margin-bottom: 2px; }
.notice-detail { font-size: .84rem; color: #4d637a; line-height: 1.62; }
.notice-hint { font-size: .78rem; color: #698099; margin-top: 4px; line-height: 1.55; }
.notice-success { background: #F2FAF5; border-color: #BFE1CF; }
.notice-success .notice-icon { background: #1C7C49; }
.notice-success .notice-title { color: #155C36; }
.notice-error { background: #FFF8F7; border-color: #F0D2CD; }
.notice-error .notice-icon { background: #B83A2E; }
.notice-error .notice-title { color: #8D2A21; }
.notice-warning { background: #FFFBF2; border-color: #F0E0BD; }
.notice-warning .notice-icon { background: #AA6A12; }
.notice-warning .notice-title { color: #7E520E; }
.notice-info { background: #F1F7FE; border-color: #C8DDF3; }
.notice-info .notice-icon { background: var(--blue); }
.notice-info .notice-title { color: var(--blue-deep); }
.st-key-page_error, .st-key-notice_error { margin: 0; }

/* Responsive */
@media (max-width: 900px) {
  .block-container { padding-left: 1.1rem; padding-right: 1.1rem; }
  .page-head h1 { font-size: 2.2rem; }
  .st-key-global_more { right: 1rem; top: .8rem; }
  .card { min-height: 0; }
}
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


SYSTEM_VERSION = "V2.4"
PROVIDER_LABELS = {"ollama": "本地 Ollama", "deepseek": "DeepSeek API", "offline": "离线模式"}


def provider_label(client: LLMClient) -> str:
    return PROVIDER_LABELS.get(client.provider, client.provider)


def card(title: str, tag: str, body: str) -> str:
    return f"<div class='card'><div class='module-tag'>{tag}</div><h3>{title}</h3><p>{body}</p></div>"


def kpi(label: str, value: str, note: str = "") -> str:
    cls = "kpi compact" if len(str(value)) > 6 else "kpi"
    return f"<div class='{cls}'><div class='label'>{label}</div><div class='value'>{value}</div><div class='note'>{note}</div></div>"


def loading_card_html(title: str, detail: str = "请稍候，完成后会自动显示结果。") -> str:
    return (
        "<div class='loading-card' role='status' aria-live='polite'>"
        "<div class='loading-ring' aria-hidden='true'></div>"
        "<div class='loading-copy'>"
        f"<div class='loading-title'>{escape(title)}</div>"
        "<div class='skeleton-line w1'></div>"
        "<div class='skeleton-line w2'></div>"
        "<div class='skeleton-line w3'></div>"
        f"<div class='loading-sub'>{escape(detail)}</div>"
        "</div></div>"
    )


@contextmanager
def loading_state(title: str, detail: str = "请稍候，完成后会自动显示结果。"):
    """Show a quiet Apple-style skeleton card while a blocking operation runs."""
    slot = st.empty()
    slot.markdown(loading_card_html(title, detail), unsafe_allow_html=True)
    try:
        yield slot
    finally:
        slot.empty()


NOTICE_ICONS = {"success": "✓", "error": "!", "warning": "!", "info": "i"}


def notice_html(kind: str, title: str, detail: str = "", hint: str = "") -> str:
    kind = kind if kind in NOTICE_ICONS else "info"
    parts = [
        f"<div class='notice notice-{kind}' role='status'>",
        f"<div class='notice-icon' aria-hidden='true'>{NOTICE_ICONS[kind]}</div>",
        "<div class='notice-body'>",
        f"<div class='notice-title'>{escape(title)}</div>",
    ]
    if detail:
        parts.append(f"<div class='notice-detail'>{escape(detail).replace(chr(10), '<br/>')}</div>")
    if hint:
        parts.append(f"<div class='notice-hint'>{escape(hint).replace(chr(10), '<br/>')}</div>")
    parts.append("</div></div>")
    return "".join(parts)


def notice(kind: str, title: str, detail: str = "", hint: str = "") -> None:
    st.markdown(notice_html(kind, title, detail, hint), unsafe_allow_html=True)


def technical_detail(raw: object, label: str = "查看技术详情（管理员）") -> None:
    text = str(raw or "").strip()
    if not text:
        return
    low = text.lower()
    markers = (
        "traceback", "error", "exception", "timeout", "connection", "http", "sql", "json",
        "duckdb", "binder", "catalog", "parser", "no such file", "not found", "unsupported",
        "invalid", "不支持的", "未声明", "字段", "查询计划", "校验未通过", "未能解析",
    )
    if len(text) <= 200 and not any(m in low for m in markers):
        return
    with st.expander(label, expanded=False):
        st.code(text[:4000], language="text")


def friendly_error_text(raw: object, default: str = "操作没有完成，请稍后重试。") -> str:
    """将异常/底层报错收敛为业务用户可读的提示；原始信息只放在管理员详情区。"""
    msg = str(raw or "").strip()
    low = msg.lower()
    if not msg:
        return default
    if any(x in low for x in ("connection", "connect", "无法连接", "connection error", "connectionrefused")):
        return "服务连接失败，请检查网络或模型服务状态后重试。"
    if any(x in low for x in ("timed out", "timeout", "超时")):
        return "服务响应超时，请稍后重试。"
    if any(x in low for x in ("401", "403", "unauthorized", "authentication", "api key", "鉴权")):
        return "接口鉴权失败，请联系管理员检查配置。"
    if any(x in low for x in ("429", "rate limit", "quota", "额度")):
        return "接口请求过于频繁或额度不足，请稍后重试。"
    if any(x in low for x in ("traceback", "binder error", "catalog error", "parser error", "duckdb", "sql 语法", "syntax error", "jsondecode", "validation error")):
        return default
    # 业务校验信息（如“操作人不能为空”）本身已是中文且短，可直接保留。
    if len(msg) <= 220 and "\n" not in msg:
        return msg
    return default


def more_menu() -> None:
    """Custom, all-Chinese overflow menu replacing Streamlit's developer menu."""
    rev = st.session_state.setdefault("more_menu_rev", 0)

    def _reload_page() -> None:
        st.session_state["more_menu_rev"] = rev + 1

    def _open_help() -> None:
        st.session_state["nav"] = "使用帮助"
        st.session_state["more_menu_rev"] = rev + 1

    with st.popover(
        "更多",
        icon=":material/more_vert:",
        type="tertiary",
        help="页面操作与帮助",
        key=f"global_more_menu_{rev}",
    ):
        st.markdown("<div class='menu-caption'>页面操作</div>", unsafe_allow_html=True)
        st.button("重新加载本页", key="more_reload", use_container_width=True, on_click=_reload_page)
        st.button("使用帮助", key="more_help", use_container_width=True, on_click=_open_help)
        manual_pdf = ROOT / "documents" / "用户使用手册.pdf"
        if manual_pdf.exists():
            st.download_button(
                "下载用户使用手册（PDF）",
                data=manual_pdf.read_bytes(),
                file_name="用户使用手册.pdf",
                mime="application/pdf",
                key="more_manual_pdf",
                use_container_width=True,
            )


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
        st.markdown("<div class='side-status warn'><span class='dot'></span>离线模式</div>", unsafe_allow_html=True)
        st.caption("不调用模型；本地检索、常用问题和标准模板仍可使用。")
    elif llm.available:
        st.markdown(
            f"<div class='side-status ok'><span class='dot'></span><span>已连接 · {escape(provider_label(llm))}</span>"
            f"<span class='model'>{escape(llm.model)}</span></div>",
            unsafe_allow_html=True,
        )
        if "0.5b" in llm.model.lower():
            st.caption("当前为轻量 0.5B 模型：适合基础操作；复杂任务建议使用 3B 或 DeepSeek API。")
    else:
        st.markdown("<div class='side-status warn'><span class='dot'></span>模型服务未就绪</div>", unsafe_allow_html=True)
        st.caption("可切换“离线模式”继续使用基础功能，或联系管理员检查模型配置。")
    if DEEPSEEK_API_KEY:
        st.caption("DeepSeek API 已配置，可在上方切换使用。")

    st.divider()
    nav = st.radio(
        "功能导航",
        ["工作台", "法规检索", "数据问答", "文书起草", "线索核查", "规则配置", "数据资产", "内容管理", "模型服务", "使用帮助", "系统信息"],
        index=0,
        key="nav",
        label_visibility="visible",
    )
    st.divider()
    st.caption("使用提示：系统输出仅供辅助参考，请结合原始材料人工复核。")
    st.caption(f"法规 {counts['docs']} 部 / {counts['regulations']} 条　·　数据资产 {data_catalog_count} 项")

# ----------------------------------------------------------------------------
# 全局右上角菜单
# ----------------------------------------------------------------------------
with st.container(key="global_more"):
    more_menu()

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
            "4. **线索核查**：点击“开始筛查”后查看命中明细与核查提示；筛查前默认不显示结果。\n"
            "5. **规则配置**：查看、启停、新增或修改核查规则，保存后下一次筛查立即生效。\n"
            "6. **数据资产 / 内容管理**：接入数据表、维护法规内容并查看变更记录。"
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
        notice("error", "法规库暂时不可用", friendly_error_text(exc), "请刷新页面重试；如仍无法加载，请联系系统管理员。")
        technical_detail(exc)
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
        with loading_state("正在检索相关法规…", "请稍候，完成后会显示参考回答和法规原文。"):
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
        hits = result.get("hits") or []
        if not hits:
            notice("info", "未找到相关法规", "系统没有检索到与当前问题匹配的法规条文。", "请尝试更具体的关键词，或把“法规范围”改为“全部法规”后重试。")
        else:
            used_llm = bool(result.get("used_llm"))
            notice(
                "success",
                "法规检索完成",
                f"已找到 {len(hits)} 条相关法规条文，" + ("并由模型生成参考回答。" if used_llm else "以下展示检索到的法规原文。"),
                "引用编号对应下方“法规原文”；请结合原文和官方最新文本核对后使用。",
            )
            provider_badge = "badge-green" if used_llm else "badge-gray"
            provider_text = (
                f"智能回答 · {PROVIDER_LABELS.get(result.get('provider'), result.get('provider'))}"
                if used_llm
                else "法规检索结果"
            )
            st.markdown(f"### 参考回答 <span class='badge {provider_badge}'>{provider_text}</span>", unsafe_allow_html=True)
            st.markdown(result.get("answer") or "")
            if result.get("warning"):
                notice("warning", "引用提示", result["warning"])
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
        "free": "全库实时 SQL（实验）",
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
        "支持补贴发放、政府采购、公务用车、法规等全部工作区数据；跨表关联或未登记的指标，推荐选“全库实时 SQL（实验）”，"
        "模型会在实时读取的全部表结构上生成只读 SQL。法规全文检索请使用“法规检索”，法规维护请使用“内容管理”。"
    )
    with st.expander("查询说明", expanded=False):
        st.markdown(
            "- 系统查询当前工作区的真实数据，不会直接生成数据；数据来源随结果展示。\n"
            "- “指标口径”适合已登记的统计问题；“常用问题”使用预置查询；其他问题会自动/手动进入“全库实时 SQL（实验）”。\n"
            "- **全库实时 SQL**：每次生成前实时读取 DuckDB 中当前全部表、视图和同名字段关联，由模型写只读 SQL；新加的表/字段不需要改代码或保存 schema 映射。\n"
            "- 模型只看到表结构、字段类型和少量说明，不接收整表数据；查询仍经只读连接、AST 校验与行数限制，结果需人工核对。"
        )
    try:
        _live_meta = load_live_schema()
    except Exception as exc:
        _live_meta = None
        st.caption("当前数据库结构暂未读取成功；查询时会再试。")
    if _live_meta:
        with st.expander(f"当前可查询的全部表（实时读取 · {_live_meta['table_count']} 个对象）", expanded=False):
            st.caption(f"结构读取时间：{_live_meta['generated_at']}。每次查询前实时读取，不使用手工保存的数据库映射。")
            _schema_rows = []
            for _t in _live_meta["tables"]:
                _schema_rows.append({
                    "表 / 视图": _t["name"],
                    "类型": "视图" if _t["kind"] == "VIEW" else "表",
                    "记录数": _t.get("row_count") if _t.get("row_count", -1) >= 0 else "—",
                    "字段数": len(_t["columns"]),
                    "字段": "、".join(c["name"] for c in _t["columns"]),
                    "说明": _t["description"] or "—",
                })
            st.dataframe(pd.DataFrame(_schema_rows), width="stretch", hide_index=True)
            if _live_meta["relationships"]:
                st.markdown("**自动发现的同名字段关联（供跨表 SQL 参考）**")
                for _rel in _live_meta["relationships"]:
                    _refs = []
                    for _ref in _rel["refs"]:
                        _refs.append(f"`{_ref['ref']}`" + ("（唯一）" if _ref.get("unique") else "（多行）"))
                    st.markdown(f"- `{_rel['column']}`：" + "、".join(_refs))
                st.caption("由当前结构和字段唯一性实时推断，不一定是数据库外键；JOIN 前请确认粒度，避免一对多造成重复计数。")
    if st.button("开始查询", type="primary", key="p2_run"):
        with loading_state("正在理解问题并查询数据…", "请稍候，完成后会显示结果与数据来源。"):
            res = ask_p2(question, llm=llm, engine=engine)
        st.session_state.p2_result = res
        label_map = {
            "semantic_llm": "按指标口径查询",
            "curated_example": "常用问题",
            "free_sql_llm": "全库实时 SQL（实验）",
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
            query_error = friendly_error_text(result["error"], "这次未能完成查询，请稍后重试。")
            query_hint = "请输入具体问题，或从上方“常用问题”中选择后填入。" if "请输入问题" in query_error else "可以换一种问法，或选择“常用问题”；如仍无法完成，请联系系统管理员。"
            notice("error", "查询未完成", query_error, query_hint)
            technical_detail(result.get("error_detail"))
        if result.get("warning"):
            notice("warning", "查询说明", result["warning"])
            technical_detail(result.get("warning_detail"), label="查看提示详情（管理员）")
        if result.get("sql"):
            method = result.get("method")
            method_labels = {
                "semantic_llm": "按指标口径查询",
                "curated_example": "常用问题",
                "free_sql_llm": "全库实时 SQL（实验）",
                "llm": "模型生成查询",
            }
            label = method_labels.get(method, method or "查询")
            badge = "badge-green" if method == "semantic_llm" else ("badge-amber" if method == "curated_example" else "badge-blue")
            df = result.get("df")
            if df is not None and not df.empty:
                notice("success", "查询成功", f"已返回 {len(df)} 行结果，本次通过“{label}”完成。", "请核对数据来源与口径；需要查看查询过程时，可展开“查看查询过程（高级）”。")
            elif df is not None:
                if "法规" in (question or "") or "法条" in (question or ""):
                    notice("info", "未找到相关记录", "当前没有符合条件的法规内容变更记录。", "“最近新增/修改的法规条文”只统计“内容管理”中产生的变更记录；系统初始导入的 827 条不计入新增。请先到“内容管理”新增或修改一条法条，再回到这里重试。")
                else:
                    notice("info", "未找到符合条件的数据", "当前查询没有返回记录。", "可以放宽筛选条件或换一种问法后重试。")
            st.markdown(f"### 查询结果 <span class='badge {badge}'>{label}</span>", unsafe_allow_html=True)
            if result.get("source_note"):
                st.caption(f"数据来源：{result['source_note']}")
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
            notice("error", "法规库暂时不可用", friendly_error_text(exc), "请刷新页面重试；如仍无法加载，请联系系统管理员。")
            technical_detail(exc)
            st.stop()
        with loading_state("正在起草报告草稿…", "请稍候，完成后会显示报告、内容核验和引用法规。"):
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
        used_llm = bool(result.get("used_llm"))
        badge = "badge-green" if used_llm else "badge-gray"
        badge_label = "智能起草 + 内容核验" if used_llm else "标准模板"
        if used_llm:
            notice("success", "报告草稿已生成", "已使用智能起草，并完成事实与法规依据的关联校验。", "请查看下方“内容核验”和“引用法规”，结合原始材料核对后使用。")
            if result.get("warning"):
                st.caption(result["warning"])
        else:
            notice("info", "已使用标准模板生成", result.get("warning") or "当前未使用智能起草，已使用标准模板生成报告草稿。", "仍请核对事实、证据与法规依据后使用。")
        st.markdown(f"### 报告草稿 <span class='badge {badge}'>{badge_label}</span>", unsafe_allow_html=True)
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
        "按当前启用规则识别补贴发放中的疑似异常线索，查看命中明细并生成核查提示。",
    )
    st.markdown("<div class='note-box'>规则命中仅作为进一步核查的线索，不构成违纪违法认定；请结合原始材料逐项核实，共用账号等弱信号需排除合理情形。</div>", unsafe_allow_html=True)
    st.write("")

    rule_load_error = None
    try:
        all_rules = list_rules(include_disabled=True)
        enabled_rules = [r for r in all_rules if r.get("enabled")]
        rule_sig = rule_signature(enabled_rules)
    except Exception as exc:
        all_rules, enabled_rules, rule_sig = [], [], ""
        rule_load_error = exc

    if rule_load_error is not None:
        notice("error", "规则配置暂时不可用", friendly_error_text(rule_load_error, "无法读取规则配置，请稍后重试。"), "请刷新页面重试；如仍失败，请联系系统管理员。")
        technical_detail(rule_load_error)
        st.stop()

    stale = st.session_state.get("p4_results") is not None and st.session_state.get("p4_signature") != rule_sig
    if stale:
        st.session_state.pop("p4_results", None)
        st.session_state.pop("p4_ai", None)
        st.session_state["p4_rule_changed"] = True

    ctx1, ctx2 = st.columns([4, 1])
    with ctx1:
        st.caption(f"当前启用 {len(enabled_rules)} 条规则（共 {len(all_rules)} 条）；规则配置修改后，下一次筛查自动使用最新版本。")
    with ctx2:
        st.button("规则配置", key="p4_go_rules", on_click=set_widget, args=("nav", "规则配置"))

    if st.session_state.get("p4_rule_changed"):
        notice("info", "规则配置已更新", "检测到规则配置发生变化，上一次筛查结果已清空。", "请点击“开始筛查”，使用最新启用的规则重新生成命中明细。")
        st.session_state.pop("p4_rule_changed", None)

    if not enabled_rules:
        notice("warning", "暂无启用的规则", "当前没有可执行的筛查规则。", "请点击“规则配置”启用或新增规则，然后返回这里开始筛查。")
        st.stop()

    run_label = "重新筛查" if st.session_state.get("p4_results") is not None else "开始筛查"
    if st.button(run_label, type="primary", key="p4_run"):
        run_error = None
        with loading_state("正在按最新启用规则筛查补贴记录…", "请稍候，完成后会显示命中明细与核查提示。"):
            try:
                new_results = run_rules(enabled_rules)
            except Exception as exc:
                run_error = exc
        if run_error is not None:
            st.session_state.pop("p4_results", None)
            st.session_state.pop("p4_ai", None)
            notice("error", "筛查未完成", friendly_error_text(run_error, "规则执行没有完成，请稍后重试。"), "请到“规则配置”检查启用规则的 SQL 能否正常执行；修改后重试。")
            technical_detail(run_error)
        else:
            st.session_state["p4_results"] = new_results
            st.session_state["p4_signature"] = rule_sig
            st.session_state["p4_ai"] = None
            st.session_state.pop("p4_rule_changed", None)
            log_activity("线索核查", "执行线索核查", "成功", f"命中 {sum(len(df) for df in new_results.values())} 条；规则 {len(enabled_rules)} 条")
            st.rerun()

    results = st.session_state.get("p4_results")
    if results is None:
        notice("info", "尚未开始筛查", f"当前已启用 {len(enabled_rules)} 条规则。点击“开始筛查”后，这里会显示命中概览、命中明细与核查提示。", "可先到“规则配置”查看、启停或新增规则；保存后回到这里重新筛查。")
        st.stop()

    total_rows = sum(len(df) for df in results.values())
    active_rules = sum(1 for df in results.values() if not df.empty)
    builtin_enabled = sum(1 for r in enabled_rules if r.get("built_in"))
    custom_enabled = len(enabled_rules) - builtin_enabled
    if total_rows:
        notice("success", "线索筛查完成", f"已按当前启用规则完成筛查，共命中 {total_rows} 条，涉及 {active_rules} 条规则。", "请结合原始材料逐条核实；规则命中不等于违纪违法。")
    else:
        notice("info", "线索筛查完成", "本次未发现命中记录。", "可在“规则配置”调整规则后重新筛查。")
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(kpi("规则命中记录", f"{total_rows}", "本轮启用规则合计，含同一记录被多条规则命中的情况"), unsafe_allow_html=True)
    with k2:
        st.markdown(kpi("有命中的规则", f"{active_rules} / {len(enabled_rules)}", f"本轮共执行 {len(enabled_rules)} 条启用规则"), unsafe_allow_html=True)
    with k3:
        st.markdown(kpi("规则来源", f"内置 {builtin_enabled} · 自定义 {custom_enabled}", "来自“规则配置”的当前启用版本"), unsafe_allow_html=True)
    st.caption("本轮使用规则：" + "、".join(f"{r['id']} {r['name']}" for r in enabled_rules))
    st.write("")

    # 命中统计图
    chart_df = pd.DataFrame(
        [{"规则": f"{r['id']} {r['name']}", "命中记录": len(results.get(r["id"], pd.DataFrame()))} for r in enabled_rules]
    ).set_index("规则")
    st.markdown("### 命中分布")
    st.bar_chart(chart_df, height=260)

    # 规则卡片
    cols = st.columns(len(enabled_rules))
    for col, rule in zip(cols, enabled_rules):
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
    tabs = st.tabs([f"{r['id']} {r['name']}（{len(results.get(r['id'], pd.DataFrame()))}）" for r in enabled_rules])
    all_hits = []
    for tab, rule in zip(tabs, enabled_rules):
        df = results.get(rule["id"], pd.DataFrame())
        with tab:
            if df.empty:
                st.caption("该规则暂无命中记录。")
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
        with loading_state("正在整理核查提示…", "请稍候，完成后会显示核查提示。"):
            ai_result = llm_brief(results, llm, rules=enabled_rules)
        st.session_state.p4_ai = ai_result
        log_activity("线索核查", "生成核查提示", "成功", f"方式：{'模型生成' if ai_result.get('used_llm') else '标准模板'}")
    ai = st.session_state.get("p4_ai")
    if ai:
        if ai.get("used_llm"):
            notice("success", "核查提示已生成", "已根据规则命中统计生成核查提示。", "以下内容仅作辅助参考，请逐条核对原始记录。")
        else:
            notice("info", "已生成标准核查提示", ai.get("warning") or "当前未调用模型，已使用标准提示。", "结果仅作辅助参考，请核对原始记录。")
        st.markdown(ai["text"])
    else:
        st.markdown(deterministic_brief(results, enabled_rules))
        if "0.5b" in (llm.model or "").lower():
            st.caption("可点击上方按钮基于命中统计生成核查提示；轻量模型效果有限，也可直接使用上方标准提示。")
        else:
            st.caption("可点击上方按钮基于命中统计生成核查提示；结果仅作辅助参考，请人工核对原始记录。")

    with st.expander("本轮规则说明（来自规则配置）"):
        for r in enabled_rules:
            st.markdown(f"- **{r['id']} · {r['name']}**（{r['risk']}风险）：{r['description']}")
        st.caption("规则可在“规则配置”中查看、启停、新增或修改；筛查只读执行，结果需要人工核对。")

# ----------------------------------------------------------------------------
# 规则配置
# ----------------------------------------------------------------------------
elif nav == "规则配置":
    page_head(
        "线索服务",
        "规则配置",
        "查看、启停、新增和修改线索核查规则；保存后立即生效，下一次筛查自动使用最新启用配置。",
    )
    if st.session_state.get("rc_flash"):
        notice("success", "操作成功", st.session_state.pop("rc_flash"), "已保存；回到“线索核查”点击“开始筛查”即可使用最新启用规则。")

    try:
        all_rules = list_rules(include_disabled=True)
        counts = audit_counts()
    except Exception as exc:
        notice("error", "规则配置暂时不可用", friendly_error_text(exc, "无法读取规则配置，请稍后重试。"), "请刷新页面重试；如仍失败，请联系系统管理员。")
        technical_detail(exc)
        st.stop()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(kpi("规则总数", f"{counts['total']}", "系统内置 + 自定义规则"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi("已启用", f"{counts['enabled']}", "下一次筛查会执行这些规则"), unsafe_allow_html=True)
    with c3:
        st.markdown(kpi("自定义规则", f"{counts['custom']}", "内置规则保留为模板"), unsafe_allow_html=True)
    with c4:
        _last = max((r.get("updated_at") or "" for r in all_rules), default="—")
        st.markdown(kpi("最近更新", _last[:16] if _last != "—" else "—", "新增、修改或启停都会留痕"), unsafe_allow_html=True)

    operator = st.text_input("操作人", value=st.session_state.get("rc_operator", "系统管理员"), key="rc_operator")
    st.caption("规则保存在本地 DuckDB；只有启用中的规则会进入下一次筛查。修改规则后请回到“线索核查”点击“开始筛查”。")

    if st.session_state.get("rc_next_mode"):
        st.session_state["rc_action"] = st.session_state.pop("rc_next_mode")
    rc_action = st.radio("规则操作", ["规则列表", "新增规则", "编辑自定义规则", "变更记录"], horizontal=True, key="rc_action")

    if rc_action == "规则列表":
        if not all_rules:
            notice("info", "暂无规则", "当前还没有任何核查规则。", "请到“新增规则”创建第一条规则。")
        else:
            rows = []
            for r in all_rules:
                rows.append({
                    "编号": r["id"],
                    "规则名称": r["name"],
                    "风险": r["risk"],
                    "状态": "启用" if r["enabled"] else "已停用",
                    "来源": "系统内置" if r["built_in"] else "自定义",
                    "版本": f"v{r['version']}",
                    "关联数据表": "、".join(rule_tables(r["sql"])) or "—",
                    "最近更新": (r["updated_at"] or "")[:16],
                })
            st.markdown("### 当前规则")
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            rule_labels = {r["id"]: f"{r['id']} · {r['name']}" for r in all_rules}
            selected_id = st.selectbox("查看规则详情", [r["id"] for r in all_rules], format_func=lambda x: rule_labels.get(x, x), key="rc_view_rule")
            sel = next(r for r in all_rules if r["id"] == selected_id)
            with st.container(border=True):
                _state_badge = "badge-green" if sel["enabled"] else "badge-gray"
                _risk_badge = "badge-red" if sel["risk"] == "高" else ("badge-amber" if sel["risk"] == "中" else "badge-blue")
                st.markdown(
                    f"**{sel['id']} · {sel['name']}**　<span class='badge {_risk_badge}'>{sel['risk']}风险</span>　"
                    f"<span class='badge {_state_badge}'>{'启用中' if sel['enabled'] else '已停用'}</span>",
                    unsafe_allow_html=True,
                )
                st.caption(f"来源：{'系统内置' if sel['built_in'] else '自定义'}　·　版本 v{sel['version']}　·　关联数据表：{'、'.join(rule_tables(sel['sql'])) or '—'}　·　最近更新：{sel['updated_at']}")
                st.markdown(f"**规则说明**：{sel['description'] or '—'}")
                st.markdown(f"**核查建议**：{sel['advice'] or '—'}")
                st.code(sel["sql"], language="sql")
                if sel["built_in"]:
                    st.caption("系统内置规则不支持直接修改；可以停用，或复制其 SQL 到“新增规则”中另存为自定义规则。")
                else:
                    st.caption("这是自定义规则，可到“编辑自定义规则”修改名称、说明或 SQL。")
            _confirm = st.checkbox(
                f"我确认{'停用' if sel['enabled'] else '启用'}规则 {sel['id']}",
                key=f"rc_toggle_confirm_{sel['id']}",
            )
            if st.button("停用该规则" if sel["enabled"] else "启用该规则", disabled=not _confirm, key=f"rc_toggle_{sel['id']}"):
                try:
                    with loading_state("正在保存规则状态并刷新筛查配置…"):
                        set_rule_enabled(sel["id"], not sel["enabled"], operator or "系统管理员", "在规则列表中" + ("停用" if sel["enabled"] else "启用"))
                except Exception as exc:
                    notice("error", "状态没有保存成功", friendly_error_text(exc, "规则状态保存失败，请稍后重试。"), "原状态保持不变；请刷新页面后重试。")
                    technical_detail(exc)
                else:
                    st.session_state["rc_flash"] = f"已{'停用' if sel['enabled'] else '启用'}规则 {sel['id']} · {sel['name']}；下一次筛查会使用最新启用配置。"
                    st.session_state["rc_next_mode"] = "规则列表"
                    st.rerun()

    elif rc_action == "新增规则":
        notice("info", "新增自定义规则", "规则 SQL 必须是一条只读 SELECT；保存前请先“校验并试跑”。保存后自动启用，并进入下一次筛查。", "需要帮助时，可先用模型根据当前全部表结构生成 SQL 草稿，再人工核对。")
        st.markdown("### 新增规则")
        n_name = st.text_input("规则名称", key="rc_new_name", placeholder="例如：同一人同月多次大额领取")
        n_risk = st.selectbox("风险等级", list(RISK_LEVELS), index=1, key="rc_new_risk")
        n_desc = st.text_area("规则说明", key="rc_new_desc", height=70, placeholder="说明这条规则筛什么记录、判断口径是什么")
        n_advice = st.text_area("核查建议", key="rc_new_advice", height=70, placeholder="提示核查人员下一步核对什么材料或情形")
        ai_cols = st.columns([1, 2])
        with ai_cols[0]:
            if st.button("用模型生成 SQL（实验）", key="rc_new_ai"):
                if not n_name.strip() or not n_desc.strip():
                    notice("warning", "请先填写规则名称和规则说明", "模型需要先了解规则需求，才能生成 SQL。")
                else:
                    ai_error = None
                    with loading_state("正在根据当前全部表结构生成规则 SQL…", "请稍候，生成后请核对并试跑。"):
                        try:
                            suggested_sql = suggest_rule_sql(n_name, n_desc, llm)
                        except Exception as exc:
                            ai_error = exc
                    if ai_error is not None:
                        notice("error", "SQL 草稿未生成", friendly_error_text(ai_error, "模型暂时没有生成可用 SQL，请稍后重试。"), "可以切换模型服务或手动编写 SQL；生成结果不会自动保存。")
                        technical_detail(ai_error)
                    else:
                        st.session_state["rc_new_sql"] = suggested_sql
                        st.session_state["rc_new_preview"] = None
                        notice("success", "SQL 草稿已生成", "已根据当前全部表结构生成 SQL 草稿并填入下方输入框。", "这是未保存的草稿；请核对表、字段和关联关系，先“校验并试跑”，再保存。")
        with ai_cols[1]:
            st.caption("模型会实时读取当前全部表/视图结构和同名字段关联；只生成 SQL 草稿，不会自动保存或启用。")
        n_sql = st.text_area("规则 SQL（单条只读 SELECT）", key="rc_new_sql", height=220, placeholder="SELECT ... FROM ... WHERE ...")
        with st.expander("SQL 编写提示"):
            st.markdown("- 只允许单条 DuckDB SELECT（可带 WITH）；禁止 INSERT/UPDATE/DDL/文件函数。\n- 表、字段可参考“数据问答 → 当前可查询的全部表（实时读取）”。\n- 建议返回记录编号、人员/对象、金额、日期等可人工核对的明细字段；明细查询加 LIMIT。\n- 被排除的合理情形（如分笔补发、家庭共用账号）请在“核查建议”里写明，由人工排除。")
        if st.button("校验并试跑", key="rc_new_test"):
            try:
                _v = validate_rule_sql(n_sql)
            except Exception as exc:
                notice("error", "试跑未通过", friendly_error_text(exc, "规则 SQL 校验未通过，请检查表名、字段名和语法。"), "请修正 SQL 后重新试跑；只有试跑通过并保存的规则才会参与筛查。")
                technical_detail(exc)
            else:
                st.session_state["rc_new_preview"] = _v
                _n_msg = "试跑通过，已返回前 5 条预览（实际结果可能更多）；" if _v.get("truncated") else f"试跑通过，命中 {_v['rows']} 条；"
                notice("success", "试跑通过", _n_msg + f"字段：{', '.join(_v['columns'])}。", "试跑不会保存或启用规则；确认结果后请勾选确认并保存。")
        _preview_new = st.session_state.get("rc_new_preview")
        if _preview_new:
            st.dataframe(_preview_new["preview"], width="stretch", hide_index=True)
            st.caption("关联数据表：" + ("、".join(_preview_new.get("tables") or []) or "—"))
        n_confirm = st.checkbox("我确认按上述 SQL 新增并启用该规则", key="rc_new_confirm")
        n_reason = st.text_input("变更说明（可选）", key="rc_new_reason", placeholder="例如：新增“同一人同月多次大额领取”规则")
        if st.button("保存并启用", type="primary", disabled=not n_confirm, key="rc_new_save"):
            try:
                with loading_state("正在保存新规则并刷新筛查配置…"):
                    _created = create_rule(n_name, n_risk, n_desc, n_advice, n_sql, True, operator or "系统管理员", n_reason)
            except Exception as exc:
                notice("error", "规则未保存", friendly_error_text(exc, "规则保存失败，请检查填写内容和 SQL。"), "请修正后重新点击“校验并试跑”，再确认保存。")
                technical_detail(exc)
            else:
                st.session_state["rc_flash"] = f"已新增并启用规则 {_created['rule_id']}；返回“线索核查”点击“开始筛查”即可使用最新配置。"
                st.session_state["rc_next_mode"] = "规则列表"
                st.rerun()

    elif rc_action == "编辑自定义规则":
        custom_rules = [r for r in all_rules if not r["built_in"]]
        if not custom_rules:
            notice("info", "暂无可编辑的自定义规则", "系统内置规则不能直接修改。", "可在“新增规则”中创建自定义规则；内置规则可复制其 SQL 作为模板。")
        else:
            edit_labels = {r["id"]: f"{r['id']} · {r['name']}" for r in custom_rules}
            edit_id = st.selectbox("选择要编辑的自定义规则", [r["id"] for r in custom_rules], format_func=lambda x: edit_labels.get(x, x), key="rc_edit_id")
            er = next(r for r in custom_rules if r["id"] == edit_id)
            ek = er["id"] + "_" + str(er["version"])
            st.markdown("### 编辑自定义规则")
            e_name = st.text_input("规则名称", value=er["name"], key=f"rc_edit_name_{ek}")
            e_risk = st.selectbox("风险等级", list(RISK_LEVELS), index=list(RISK_LEVELS).index(er["risk"]) if er["risk"] in RISK_LEVELS else 1, key=f"rc_edit_risk_{ek}")
            e_desc = st.text_area("规则说明", value=er["description"], key=f"rc_edit_desc_{ek}", height=70)
            e_advice = st.text_area("核查建议", value=er["advice"], key=f"rc_edit_advice_{ek}", height=70)
            e_sql = st.text_area("规则 SQL（单条只读 SELECT）", value=er["sql"], key=f"rc_edit_sql_{ek}", height=220)
            if st.button("校验并试跑", key=f"rc_edit_test_{ek}"):
                try:
                    _ev = validate_rule_sql(e_sql)
                except Exception as exc:
                    notice("error", "试跑未通过", friendly_error_text(exc, "规则 SQL 校验未通过，请检查表名、字段名和语法。"), "请修正 SQL 后重新试跑；试跑不会修改已保存的规则。")
                    technical_detail(exc)
                else:
                    st.session_state["rc_edit_preview"] = _ev
                    st.session_state["rc_edit_preview_id"] = ek
                    _e_msg = "试跑通过，已返回前 5 条预览（实际结果可能更多）；" if _ev.get("truncated") else f"试跑通过，命中 {_ev['rows']} 条；"
                    notice("success", "试跑通过", _e_msg + f"字段：{', '.join(_ev['columns'])}。", "试跑不会保存；确认后请勾选确认并保存修改。")
            _preview_edit = st.session_state.get("rc_edit_preview")
            if _preview_edit and st.session_state.get("rc_edit_preview_id") == ek:
                st.dataframe(_preview_edit["preview"], width="stretch", hide_index=True)
            e_confirm = st.checkbox("我确认保存该规则的修改", key=f"rc_edit_confirm_{ek}")
            e_reason = st.text_input("变更说明（可选）", key=f"rc_edit_reason_{ek}", placeholder="例如：调整阈值或增加排除条件")
            if st.button("保存修改", type="primary", disabled=not e_confirm, key=f"rc_edit_save_{ek}"):
                try:
                    with loading_state("正在保存规则修改并刷新筛查配置…"):
                        _updated = update_rule(edit_id, e_name, e_risk, e_desc, e_advice, e_sql, operator or "系统管理员", e_reason)
                except Exception as exc:
                    notice("error", "修改未保存", friendly_error_text(exc, "规则修改没有保存成功，请稍后重试。"), "原规则保持不变；请修正后重新试跑并保存。")
                    technical_detail(exc)
                else:
                    st.session_state["rc_flash"] = f"已保存规则 {edit_id} 的修改（v{_updated['version']}）；下一次筛查会使用新版本。"
                    st.session_state["rc_next_mode"] = "规则列表"
                    st.rerun()
            st.caption("提示：编辑只对自定义规则开放；内置规则可在“规则列表”中停用，或复制其 SQL 到“新增规则”中另存。")

    elif rc_action == "变更记录":
        st.markdown("### 规则变更记录")
        changes = recent_rule_changes(limit=50)
        if changes.empty:
            notice("info", "暂无变更记录", "规则新增、修改、启停后，这里会留下记录。")
        else:
            st.dataframe(changes, width="stretch", hide_index=True)
            st.caption("包含内置规则初始化、新增、修改、启用、停用；每次保存都会记录操作人、时间和说明。")

# ----------------------------------------------------------------------------
# 数据资产
# ----------------------------------------------------------------------------
elif nav == "数据资产":
    page_head(
        "数据管理",
        "数据资产",
        "查看数据目录、字段和质量信息，接入新数据表并核对查询结果。",
    )
    if st.session_state.get("asset_flash"):
        flash = st.session_state.pop("asset_flash")
        notice(flash.get("kind", "success"), flash.get("title", "操作成功"), flash.get("detail", ""))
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
        notice("info", "数据目录为空", "当前还没有登记任何数据资产。", "请先完成数据接入。")

    st.markdown("### 新增数据表：公务用车使用记录")
    st.markdown(
        "通过一份 CSV 文件完成数据表接入：系统会检查字段完整性和数据质量，确认后写入当前工作区，并可在数据问答中查询。"
    )
    st.caption("数据文件：vehicle_usage.csv")
    try:
        profile_df, metrics, checks = profile_vehicle_usage()
    except Exception as exc:
        notice("error", "数据源不可用", friendly_error_text(exc, "无法读取待接入的数据文件，请稍后重试。"), "请确认数据文件存在且格式正确；如仍无法读取，请联系系统管理员。")
        technical_detail(exc)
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
            notice("success", "数据已接入", "公务用车使用记录已接入当前工作区，并登记到数据资产目录。", "可在下方查看查询验证结果，或前往“数据问答”查询相关指标。")
            st.markdown("**查询验证：按用途统计用车次数与里程**")
            try:
                st.dataframe(vehicle_validation(), width="stretch", hide_index=True)
            except Exception as exc:
                notice("warning", "查询验证失败", friendly_error_text(exc, "接入已完成，但查询验证暂时失败。"), "请点击“重新接入”重试；如仍失败，请联系系统管理员。")
                technical_detail(exc)
            st.caption("接入后可在“数据问答”中尝试：各车辆的行驶里程合计、周末用车次数最多的3辆车、各用途的用车次数。")
            st.button("去数据问答验证", key="asset_go_p2_vehicle", on_click=go_vehicle_query)
        else:
            notice("info", "尚未接入公务用车使用记录", "当前工作区还没有这张数据表。", "点击下方“执行接入”即可完成接入与查询验证。")

        if st.button("重新接入" if exists else "执行接入", type="primary", key="asset_ingest_btn"):
            try:
                with loading_state("正在检查数据并写入当前工作区…", "请稍候，完成后会显示查询验证结果。"):
                    summary = ingest_vehicle_usage()
                st.session_state["asset_ingest_result"] = summary
                rows = summary.get("metrics", {}).get("rows", "")
                st.session_state["asset_flash"] = {
                    "kind": "success",
                    "title": "数据接入成功",
                    "detail": f"公务用车使用记录已写入当前工作区（{rows} 条），并已更新数据资产目录。",
                }
                st.rerun()
            except Exception as exc:
                notice("error", "数据接入未完成", friendly_error_text(exc, "数据接入过程中出现异常，请稍后重试。"), "如多次失败，请联系系统管理员并提供操作时间。")
                technical_detail(exc)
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
        notice("error", "法规内容库暂时不可用", friendly_error_text(exc, "无法读取法规内容，请稍后重试。"), "如为首次部署，请联系系统管理员初始化数据服务；刷新页面无效时请提供操作时间。")
        technical_detail(exc)
        st.stop()

    if st.session_state.get("cm_flash"):
        notice("success", "操作成功", st.session_state.pop("cm_flash"), "变更已生效，可在“变更记录”中查看版本；需要时可回滚。")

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
            notice("info", "暂无可维护的法规", "当前没有可编辑的法规目录。", "请先到“新增法规”创建法规。")
        else:
            doc_id = st.selectbox("选择法规", doc_ids, format_func=lambda d: doc_labels.get(d, d), key="cm_edit_doc")
            search = st.text_input("筛选条号或关键词", key="cm_edit_search", placeholder="例如：处分种类 / 第一百五十八条")
            arts = list_articles(doc_id, search or "", include_retired=True)
            if arts.empty:
                notice("info", "未找到匹配的法条", "当前筛选条件下没有法条。", "请调整关键词或切换法规后重试。")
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
                        notice("warning", "该法条已停用", "停用的法条不会出现在法规检索和文书引用中。", "填写变更说明后，可点击“恢复该法条”重新启用。")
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
                                with loading_state("正在保存修改并更新内容…"):
                                    update_article(aid, new_no, new_text, reason, operator)
                            except Exception as exc:
                                notice("error", "保存未完成", friendly_error_text(exc, "修改没有保存成功，请稍后重试。"), "请检查填写内容；原内容不会被覆盖。")
                                technical_detail(exc)
                            else:
                                get_index.clear()
                                get_counts.clear()
                                st.session_state["cm_flash"] = f"已发布修改：《{art['short_title']}》{new_no}；法规检索与文书起草已使用新内容。"
                                st.rerun()
                    with b2:
                        if art["status"] == "active":
                            if st.button("停用该法条", disabled=not confirm, key=f"cm_edit_retire_{aid}"):
                                try:
                                    with loading_state("正在停用法条并更新内容…"):
                                        set_article_status(aid, "retired", reason, operator)
                                except Exception as exc:
                                    notice("error", "停用未完成", friendly_error_text(exc, "停用操作没有完成，请稍后重试。"), "原法条状态没有被改变。")
                                    technical_detail(exc)
                                else:
                                    get_index.clear()
                                    get_counts.clear()
                                    st.session_state["cm_flash"] = f"已停用：《{art['short_title']}》{art['article_no']}；不再进入法规检索与文书引用，变更记录已保留。"
                                    st.rerun()
                        else:
                            if st.button("恢复该法条", disabled=not confirm, key=f"cm_edit_restore_{aid}"):
                                try:
                                    with loading_state("正在恢复法条并更新内容…"):
                                        set_article_status(aid, "active", reason, operator)
                                except Exception as exc:
                                    notice("error", "恢复未完成", friendly_error_text(exc, "恢复操作没有完成，请稍后重试。"), "原法条状态没有被改变。")
                                    technical_detail(exc)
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
            notice("info", "暂无可维护的法规", "当前没有可编辑的法规目录。", "请先到“新增法规”创建法规。")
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
                    with loading_state("正在发布新法条并更新内容…"):
                        add_article(doc_id, an, at, reason, operator)
                except Exception as exc:
                    notice("error", "新增未完成", friendly_error_text(exc, "新法条没有发布成功，请稍后重试。"), "请检查条号是否重复、正文是否为空；修改后再次提交。")
                    technical_detail(exc)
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
                with loading_state("正在发布新法规并更新内容…"):
                    add_document(nd_id, nd_title, nd_short, nd_url, nd_note, nd_no, nd_text, reason, operator)
            except Exception as exc:
                notice("error", "法规发布未完成", friendly_error_text(exc, "新法规没有发布成功，请稍后重试。"), "请检查法规编码、名称、条号等填写内容；修改后再次提交。")
                technical_detail(exc)
            else:
                get_index.clear()
                get_counts.clear()
                st.session_state["cm_flash"] = f"已新增并发布法规：{nd_short}（{nd_id}）；已可用于法规检索与文书起草。"
                st.rerun()

    elif action == "变更记录":
        st.markdown("### 变更记录与回滚")
        logs = recent_changes(limit=40)
        if logs.empty:
            notice("info", "暂无变更记录", "当前还没有法规内容变更的历史记录。", "发布或修改一条法条后，变更记录会显示在这里。")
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
                        with loading_state("正在回滚变更并更新内容…"):
                            rollback_change(int(cid), rop)
                    except Exception as exc:
                        notice("error", "回滚未完成", friendly_error_text(exc, "回滚操作没有完成，请稍后重试。"), "当前内容保持不变；如多次失败，请联系系统管理员。")
                        technical_detail(exc)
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

    st.markdown("### 接口连通性检查")
    st.markdown("点击下方按钮，向当前模型服务发送一次最小请求，确认接口是否可用；检查结果会显示成功或失败原因。")
    if st.button("测试当前模型连接", key="model_probe_btn"):
        with loading_state("正在测试模型接口…", "请稍候，正在向当前模型发送一次最小请求。"):
            probe = probe_connection(llm)
        probe["mode"] = mode_map[mode_label]
        st.session_state["model_probe"] = probe
        log_activity(
            "模型服务",
            "测试模型连接",
            "成功" if probe.get("ok") else "失败",
            f"{probe.get('title', '连通性检查')} · {probe.get('detail', '')[:100]}",
        )
    probe_result = st.session_state.get("model_probe")
    if probe_result and probe_result.get("mode") == mode_map[mode_label]:
        if probe_result.get("ok"):
            kind = "success" if probe_result.get("used_llm") else "info"
            hint = "当前服务可用于后续查询与生成。" if probe_result.get("used_llm") else "可继续使用本地检索、预置查询和标准模板。"
            notice(kind, probe_result.get("title", "接口连接成功"), probe_result.get("detail", ""), hint)
        else:
            notice("error", probe_result.get("title", "接口连接失败"), probe_result.get("detail", ""), "可以切换到“离线模式”继续使用基础功能，或检查模型服务配置后重试。")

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
        "3. 在“数据资产”查看数据目录、接入新表；在“内容管理”维护法规内容；在“规则配置”维护线索核查规则。\n"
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
        "- **如何新增/修改法条**：进入“内容管理”，选择“新增法规 / 新增法条 / 修改法条”。\n"
        "- **右上角“更多”菜单能做什么**：重新加载本页、使用帮助、下载用户使用手册（PDF）。\n"
        "- **需要录屏时怎么办**：系统不内置录屏入口，请使用操作系统自带录屏工具（macOS 可用 Shift+Command+5 或 QuickTime Player）。\n"
        "- **页面上的绿色或红色提示是什么意思**：绿色表示操作成功；红色表示未完成，下方会说明原因和建议，管理员可展开“查看技术详情”排查。\n"
        "- **如何确认模型接口正常**：进入“模型服务”，点击“测试当前模型连接”；成功会显示“接口连接成功”和响应耗时，失败会给出原因建议。\n"
        "- **如何按全部表实时生成 SQL**：在“数据问答”的查询方式中选择“全库实时 SQL（实验）”；系统每次查询前实时读取当前全部表/视图结构和同名字段关联，无需保存表结构映射。\n"
        "- **新增数据表后要手工登记结构吗**：全库实时 SQL 会自动读取新表；但若想把新表纳入“指标口径”或“常用问题”，仍需按数据接入流程登记与测试。\n"
        "- **为什么进入“线索核查”没有显示结果**：系统默认不自动执行规则；点击“开始筛查”后才显示命中概览、明细与核查提示，避免等待和展示旧结果。\n"
        "- **修改规则后什么时候生效**：在“规则配置”保存后立即生效；回到“线索核查”点击“开始筛查”，旧结果会自动清空并以最新启用规则重算。\n"
        "- **内置规则可以修改吗**：内置规则可停用，不支持直接改 SQL；可在“新增规则”中复制其 SQL，或用模型根据当前全库结构生成 SQL 后另存为自定义规则。\n"
        "- **规则 SQL 怎么来**：在“规则配置 → 新增规则”中，可点击“用模型生成 SQL（实验）”；系统会实时读取当前全部表结构生成 SQL 草稿，请核对、试跑并人工确认后再保存。"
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
