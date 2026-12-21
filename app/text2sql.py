"""P2：自然语言问数（DuckDB + 只读连接 + SQL 校验 + 示例库兜底）。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

from .llm import LLMClient, LLMUnavailable

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei_demo.duckdb"

# 演示用示例问题 + 经过人工校验的 DuckDB SQL
EXAMPLES: list[dict[str, str]] = [
    {
        "question": "各省政府采购项目数量和预算总额排名",
        "sql": """SELECT province,
       COUNT(*) AS project_count,
       ROUND(SUM(budget_wan), 2) AS budget_total_wan
FROM procurement_projects
WHERE province <> '部委'
  AND province IS NOT NULL
  AND province <> ''
GROUP BY province
ORDER BY budget_total_wan DESC NULLS LAST""",
    },
    {
        "question": "政府采购各采购阶段的项目数量和预算总额",
        "sql": """SELECT phase,
       COUNT(*) AS project_count,
       ROUND(SUM(budget_wan), 2) AS budget_total_wan
FROM procurement_projects
GROUP BY phase
ORDER BY project_count DESC""",
    },
    {
        "question": "预算金额最高的5个政府采购项目",
        "sql": """SELECT title, agency, province, budget_wan, date
FROM procurement_projects
WHERE budget_wan IS NOT NULL
ORDER BY budget_wan DESC
LIMIT 5""",
    },
    {
        "question": "各补贴项目的发放总额、发放人次和领取人数",
        "sql": """SELECT project,
       ROUND(SUM(amount), 2) AS total_amount,
       COUNT(*) AS payment_count,
       COUNT(DISTINCT person_id) AS person_count
FROM benefit_payments
GROUP BY project
ORDER BY total_amount DESC""",
    },
    {
        "question": "各村领取补贴的人数和总金额",
        "sql": """SELECT p.village,
       COUNT(DISTINCT bp.person_id) AS person_count,
       ROUND(SUM(bp.amount), 2) AS total_amount
FROM benefit_payments bp
JOIN persons p USING (person_id)
GROUP BY p.village
ORDER BY total_amount DESC""",
    },
    {
        "question": "哪些人去世后仍在领取补贴",
        "sql": """SELECT name, village, person_id, death_date,
       payment_id, project, amount, pay_date
FROM benefit_payment_details
WHERE death_date IS NOT NULL
  AND pay_date > death_date
ORDER BY pay_date""",
    },
    {
        "question": "同一银行账号被多个不同人员使用的账号",
        "sql": """SELECT bank_account,
       COUNT(DISTINCT person_id) AS person_count,
       STRING_AGG(DISTINCT name, '、') AS names
FROM benefit_payment_details
GROUP BY bank_account
HAVING COUNT(DISTINCT person_id) > 1
ORDER BY person_count DESC""",
    },
    {
        "question": "同一人同一项目同一天同一金额重复领取的记录",
        "sql": """SELECT person_id, name, project, pay_date, amount,
       COUNT(*) AS duplicate_count,
       STRING_AGG(payment_id, ',') AS payment_ids
FROM benefit_payment_details
GROUP BY person_id, name, project, pay_date, amount
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC""",
    },
    {
        "question": "最近新增的法规条文",
        "aliases": ["最近新增的法规有什么", "最近新增的法规有哪些", "最近新增法条", "最新新增的法规条文", "最近新增加了哪些法条"],
        "sql": """SELECT created_at AS "时间",
       short_title AS "法规",
       article_no AS "条号",
       article_text AS "条文内容",
       reason AS "变更说明",
       operator AS "操作人"
FROM regulation_content_updates
WHERE action = '新增法条'
ORDER BY change_id DESC
LIMIT 20""",
    },
    {
        "question": "最近修改的法规条文",
        "aliases": ["最近修改的法规有什么", "最近修改了哪些法条", "最近修订的法规条文", "最近改动的法规条文"],
        "sql": """SELECT created_at AS "时间",
       short_title AS "法规",
       article_no AS "条号",
       before_text AS "原条文",
       article_text AS "修改后条文",
       reason AS "变更说明",
       operator AS "操作人"
FROM regulation_content_updates
WHERE action = '修改法条'
ORDER BY change_id DESC
LIMIT 20""",
    },
]

SCHEMA_TEXT = """可查询的表（DuckDB）：
1. procurement_projects：公开政府采购项目
   （注意：本演示数据只覆盖文宣/文旅行业信息化采购，不等于全部政府采购，不能回答“全国全部采购”的问题）
   - id (TEXT), title (TEXT), url (TEXT), industry (TEXT), province (TEXT), phase (TEXT)
   - budget_wan (DOUBLE，万元), agency (TEXT), agent (TEXT), date (DATE)
   - is_it (BOOLEAN), it_type (TEXT), is_ministry (BOOLEAN), winner (TEXT)
2. persons：合成人员信息
   - person_id, name, id_card_masked, village, phone_masked, status（正常/死亡）, death_date (DATE), bank_account
3. benefit_payments：合成惠民补贴发放记录
   - payment_id, person_id, project, amount (DOUBLE，元), pay_date (DATE), bank_account, approver
4. benefit_payment_details：视图 = benefit_payments + name, village, status, death_date
5. regulation_documents：法规内容主库（管理台“内容维护”维护）
   - doc_id (TEXT), title (TEXT), short_title (TEXT), source_url (TEXT), note (TEXT), status (TEXT), version (INTEGER), updated_at (TIMESTAMP), updated_by (TEXT)
6. regulation_articles：法规条文主记录
   - article_id (BIGINT), doc_id (TEXT), article_no (TEXT), article_index (INTEGER), text (TEXT), status (TEXT), version (INTEGER), updated_at (TIMESTAMP), updated_by (TEXT)
7. regulation_change_log：法规内容变更记录（初始化导入 + 管理台维护）
   - change_id, record_type, doc_id, article_id, article_no, action, before_json, after_json, reason, operator, created_at
8. regulation_content_updates：法规内容变更视图（法条级；来自 regulation_change_log）
   - change_id, created_at (TIMESTAMP), action（新增法条/修改法条/停用法条/恢复法条/回滚法条）, doc_id, short_title, article_id, article_no, reason, operator, article_text, before_text, article_status

要求：
- 只生成一条 DuckDB SELECT（可以带 WITH），不要生成任何写入/DDL/文件函数。
- 金额单位注意：procurement_projects.budget_wan 是万元；benefit_payments.amount 是元。
- 尽量给聚合结果一个清晰别名；排序时考虑 NULL。
- 只输出 SQL 本体，不要 Markdown 代码围栏，不要解释。"""

FORBIDDEN_FUNCS = {
    "read_csv", "read_csv_auto", "read_parquet", "read_json", "read_json_auto", "read_text",
    "read_blob", "glob", "httpfs", "parquet_scan", "csv_scan", "query", "query_table",
    "sqlite_scan", "postgres_scan", "mysql_scan", "iceberg_scan", "delta_scan",
}
FORBIDDEN_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|copy|attach|detach|pragma|call|export|import|install|load|checkpoint|vacuum|truncate|grant|revoke|merge)\b",
    re.IGNORECASE,
)


class SQLValidationError(ValueError):
    pass


FEWSHOT = "\n\n".join(
    f"问题：{ex['question']}\nSQL：{ex['sql']}" for ex in EXAMPLES
)


def extract_sql(raw: str) -> str:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    # 模型偶尔会先写解释；优先取第一个 SELECT/WITH 开始的内容
    m = re.search(r"(?ims)^\s*(?:WITH\b|SELECT\b).*", text)
    if m:
        text = m.group(0)
    text = text.split(";")[0].strip()
    return text


def validate_sql(sql: str) -> None:
    if not sql or len(sql) > 6000:
        raise SQLValidationError("SQL 为空或过长。")
    if FORBIDDEN_KEYWORDS.search(sql):
        raise SQLValidationError("SQL 包含被禁止的写操作或管理语句。")
    if re.search(r"\b(select|with)\b", sql, flags=re.I) is None:
        raise SQLValidationError("只允许 SELECT / WITH 查询。")
    try:
        expressions = sqlglot.parse(sql, read="duckdb")
    except Exception as exc:
        raise SQLValidationError(f"SQL 解析失败：{exc}") from exc
    if len(expressions) != 1 or expressions[0] is None:
        raise SQLValidationError("只允许单条 SQL。")
    root = expressions[0]
    if not isinstance(root, (exp.Select, exp.Union)):
        raise SQLValidationError(f"不允许的 SQL 类型：{type(root).__name__}")
    for func in root.find_all(exp.Func):
        name = func.sql_name().lower() if hasattr(func, "sql_name") else ""
        if name in FORBIDDEN_FUNCS:
            raise SQLValidationError(f"不允许调用函数：{name}")


def execute_sql(sql: str, max_rows: int = 200) -> pd.DataFrame:
    validate_sql(sql)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        con.execute("SET enable_external_access = false")
    except Exception:
        pass
    try:
        cur = con.execute(sql)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows + 1)
        truncated = len(rows) > max_rows
        rows = rows[:max_rows]
        df = pd.DataFrame(rows, columns=columns)
        df.attrs["truncated"] = truncated
        return df
    finally:
        con.close()


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def match_example(question: str, threshold: float = 0.62) -> dict[str, str] | None:
    q = _norm(question)
    if not q:
        return None
    best = None
    best_score = 0.0
    for ex in EXAMPLES:
        candidates = [ex["question"]] + list(ex.get("aliases", []))
        for candidate in candidates:
            score = SequenceMatcher(None, q, _norm(candidate)).ratio()
            if score > best_score:
                best, best_score = ex, score
    if best_score >= threshold:
        return best
    return None


def _source_note(sql: str) -> str:
    sources: list[str] = []
    if "procurement_projects" in sql:
        sources.append("公开政府采购数据（ccgp_data.json，369 条，预算覆盖率有限）")
    if any(t in sql for t in ("benefit_", "persons")):
        sources.append("合成补贴数据（虚构人员与账号，仅用于演示）")
    if "vehicle_usage" in sql:
        sources.append("合成公务用车使用记录（模拟接入，180 条）")
    if "regulation_" in sql:
        sources.append("法规内容主库的变更记录（DuckDB；初始化导入不计入新增法条）")
    if not sources:
        return "未识别到数据来源，请检查 SQL。"
    return ("使用了" if len(sources) == 1 else "同时使用了") + "、".join(sources) + "。"


def ask(question: str, llm: LLMClient | None = None, max_rows: int = 200, prefer_llm: bool = False) -> dict[str, Any]:
    question = (question or "").strip()
    result: dict[str, Any] = {
        "question": question,
        "sql": None,
        "df": None,
        "method": None,
        "warning": None,
        "source_note": None,
        "error": None,
    }
    if not question:
        result["error"] = "请输入问题。"
        return result

    ex = match_example(question)

    # 已知示例默认走人工校验过的 SQL，保证演示稳定；也可勾选“让大模型生成”观察真实 NL2SQL。
    if ex and not prefer_llm:
        try:
            df = execute_sql(ex["sql"], max_rows=max_rows)
            result.update({
                "sql": ex["sql"],
                "df": df,
                "method": "curated_example",
                "source_note": _source_note(ex["sql"]),
                "warning": "这是示例问题，使用已校验 SQL；勾选“让大模型生成 SQL”可观察模型生成过程（失败会自动回退）。",
            })
            return result
        except Exception as exc:
            result["warning"] = f"示例 SQL 执行失败：{exc}；尝试改用大模型生成。"

    # 大模型生成（可用时）；自定义问题也走这里
    if llm and llm.provider != "offline":
        messages = [
            {"role": "system", "content": "你是严谨的 DuckDB SQL 助手。只输出一条 SELECT 查询，不要解释。"},
            {
                "role": "user",
                "content": (
                    f"{SCHEMA_TEXT}\n\n参考示例：\n{FEWSHOT}\n\n"
                    f"请回答上面的新问题，只输出一条 SQL（不要解释、不要 Markdown 代码围栏）：\n"
                    f"问题：{question}\nSQL："
                ),
            },
        ]
        try:
            raw = llm.chat(messages, temperature=0.0, max_tokens=600)
            sql = extract_sql(raw)
            df = execute_sql(sql, max_rows=max_rows)
            result.update({"sql": sql, "df": df, "method": "llm", "source_note": _source_note(sql)})
            return result
        except (LLMUnavailable, SQLValidationError, Exception) as exc:
            result["warning"] = f"大模型 SQL 生成/校验未通过：{exc}。尝试使用校验示例库。"

    # 离线/失败兜底：匹配示例库
    if ex:
        try:
            df = execute_sql(ex["sql"], max_rows=max_rows)
            result.update({
                "sql": ex["sql"],
                "df": df,
                "method": "curated_example",
                "source_note": _source_note(ex["sql"]),
                "warning": (result["warning"] or "") + (" " if result.get("warning") else "") + "当前使用已校验示例 SQL，未调用大模型。",
            })
            return result
        except Exception as exc:
            result["error"] = f"示例 SQL 执行失败：{exc}"

    result["error"] = result["error"] or "无法将该问题转换为可执行 SQL。请换一种问法，或在离线模式下选择页面上的示例问题。"
    return result
