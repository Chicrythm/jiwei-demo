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

from .live_schema import build_live_schema_text
from .llm import LLMClient, LLMUnavailable

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei.duckdb"

# 常用问题 + 经过人工校验的 DuckDB SQL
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
        sources.append("公开政府采购数据（369 条，预算覆盖有限）")
    if any(t in sql for t in ("benefit_", "persons")):
        sources.append("补贴发放数据（预置）")
    if "vehicle_usage" in sql:
        sources.append("公务用车使用记录（180 条）")
    if "regulation_content_updates" in sql:
        sources.append("法规内容变更记录（初始化导入不计入新增法条）")
    elif "regulation_" in sql:
        sources.append("法规内容数据")
    if "data_dictionary" in sql:
        sources.append("数据字典")
    if "anomaly_rule" in sql:
        sources.append("核查规则配置")
    if not sources:
        return "来自当前工作区数据（全库实时结构）。"
    return ("使用了" if len(sources) == 1 else "同时使用了") + "、".join(sources) + "。"


def ask(question: str, llm: LLMClient | None = None, max_rows: int = 200, prefer_llm: bool = False) -> dict[str, Any]:
    question = (question or "").strip()
    result: dict[str, Any] = {
        "question": question,
        "sql": None,
        "df": None,
        "method": None,
        "warning": None,
        "warning_detail": None,
        "source_note": None,
        "error": None,
        "error_detail": None,
    }
    if not question:
        result["error"] = "请输入问题。"
        return result

    ex = match_example(question)

    # 已收录的问题优先走预置查询；自由探索可在全库实时 SQL 模式下进行。
    if ex and not prefer_llm:
        try:
            df = execute_sql(ex["sql"], max_rows=max_rows)
            result.update({
                "sql": ex["sql"],
                "df": df,
                "method": "curated_example",
                "source_note": _source_note(ex["sql"]),
                "warning": "已使用预置查询；如需跨表自由探索，可选择“全库实时 SQL（实验）”。",
            })
            return result
        except Exception as exc:
            result["warning"] = f"预置查询执行失败：{exc}；将尝试生成查询。"

    # 大模型生成（可用时）；自定义问题也走这里。
    # 表结构在每次请求时从当前 DuckDB 实时读取（全部表/视图 + 同名关联字段），不保存手工 schema。
    if llm and llm.provider != "offline":
        try:
            live_schema_text = build_live_schema_text()
        except Exception as exc:
            result["error"] = "读取当前数据库结构失败，请稍后重试或联系管理员。"
            result["error_detail"] = str(exc)
            return result
        messages = [
            {
                "role": "system",
                "content": (
                    "你是严谨的 DuckDB SQL 助手。你会收到当前数据库实时读取的全部表、视图结构，"
                    "以及可参考的同名字段关联提示。请根据问题选择必要的表；需要跨表时使用显式 JOIN。"
                    "只输出一条 SELECT 查询，不要解释。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"{live_schema_text}\n\n参考示例：\n{FEWSHOT}\n\n"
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
            result["warning"] = f"模型生成的查询未通过校验：{exc}。将尝试使用常用问题。"

    # 离线/失败兜底：匹配示例库
    if ex:
        try:
            df = execute_sql(ex["sql"], max_rows=max_rows)
            result.update({
                "sql": ex["sql"],
                "df": df,
                "method": "curated_example",
                "source_note": _source_note(ex["sql"]),
                "warning": (result["warning"] or "") + (" " if result.get("warning") else "") + "已使用预置查询。",
            })
            return result
        except Exception as exc:
            result["error"] = "预置查询暂时无法执行，请稍后重试或联系管理员。"
            result["error_detail"] = str(exc)

    result["error"] = result["error"] or "暂时无法回答这个问题，请换一种问法，或选择页面上的常用问题。"
    return result
