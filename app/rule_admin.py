"""线索核查规则：DuckDB 持久化、启停、新增/修改、版本记录。

运行时不再直接读取代码里的三条常量规则；当前启用规则从 `anomaly_rules` 读取，
`app/anomaly.py` 只负责执行规则 SQL 与生成提示。
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import sqlglot
from sqlglot import exp

from .text2sql import SQLValidationError, execute_sql, validate_sql

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei.duckdb"

RULE_TABLE = "anomaly_rules"
VERSION_TABLE = "anomaly_rule_versions"
RISK_LEVELS = ("高", "中", "低")


BUILTIN_RULES: list[dict[str, str]] = [
    {
        "id": "R1",
        "name": "死亡后继续领取",
        "risk": "高",
        "description": "人员死亡日期之后仍有补贴发放记录。",
        "advice": "核对死亡证明、户籍注销记录、补贴发放台账及实际领取人；确认是否存在冒领、代领或审核不严。",
        "sql": """SELECT payment_id, person_id, name, village, project, amount, pay_date,
       death_date, bank_account, approver
FROM benefit_payment_details
WHERE death_date IS NOT NULL
  AND pay_date > death_date
ORDER BY pay_date, person_id""",
    },
    {
        "id": "R2",
        "name": "疑似重复发放",
        "risk": "中",
        "description": "同一人员、同一项目、同一发放日期、同一金额出现多笔记录。",
        "advice": "核对是否重复申报、重复发放，或是否属于分笔补发、合并发放等合理情形。",
        "sql": """WITH flagged AS (
    SELECT *,
           COUNT(*) OVER (PARTITION BY person_id, project, pay_date, amount) AS group_count
    FROM benefit_payment_details
)
SELECT payment_id, person_id, name, village, project, amount, pay_date,
       bank_account, approver, group_count
FROM flagged
WHERE group_count > 1
ORDER BY person_id, pay_date, payment_id""",
    },
    {
        "id": "R3",
        "name": "多人共用银行账号",
        "risk": "中",
        "description": "同一银行账号被多个不同人员使用。",
        "advice": "核对账户实际控制人、家庭关系、代领授权等；家庭成员共用账户可能属于正常情形，这是需要人工排除的弱信号。",
        "sql": """WITH flagged AS (
    SELECT *,
           COUNT(DISTINCT person_id) OVER (PARTITION BY bank_account) AS account_person_count
    FROM benefit_payment_details
)
SELECT payment_id, person_id, name, village, project, amount, pay_date,
       bank_account, approver, account_person_count
FROM flagged
WHERE account_person_count > 1
ORDER BY bank_account, person_id, pay_date""",
    },
]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _rule_sort_key(rule_id: str) -> tuple[int, str]:
    m = re.match(r"^R(\d+)$", rule_id or "")
    return (int(m.group(1)) if m else 10**6, rule_id or "")


def ensure_rule_tables() -> None:
    """Create rule tables and seeded built-in rules once (idempotent)."""
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {RULE_TABLE} (
                rule_id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL,
                risk VARCHAR NOT NULL,
                description VARCHAR,
                advice VARCHAR,
                sql VARCHAR NOT NULL,
                enabled BOOLEAN NOT NULL DEFAULT TRUE,
                built_in BOOLEAN NOT NULL DEFAULT FALSE,
                version INTEGER NOT NULL DEFAULT 1,
                owner VARCHAR,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        con.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {VERSION_TABLE} (
                change_id BIGINT PRIMARY KEY,
                rule_id VARCHAR,
                action VARCHAR,
                before_json VARCHAR,
                after_json VARCHAR,
                reason VARCHAR,
                operator VARCHAR,
                created_at TIMESTAMP
            )
            """
        )
        try:
            con.execute("CREATE SEQUENCE IF NOT EXISTS anomaly_rule_version_seq START 1")
        except Exception:
            pass
        count = con.execute(f"SELECT COUNT(*) FROM {RULE_TABLE}").fetchone()[0]
        if count == 0:
            now = _now()
            for seed in BUILTIN_RULES:
                after = {**seed, "enabled": True, "built_in": True, "version": 1}
                con.execute(
                    f"INSERT INTO {RULE_TABLE} VALUES (?, ?, ?, ?, ?, ?, TRUE, TRUE, 1, ?, ?, ?)",
                    [seed["id"], seed["name"], seed["risk"], seed["description"], seed["advice"], seed["sql"], "系统内置", now, now],
                )
                cid = con.execute("SELECT nextval('anomaly_rule_version_seq')").fetchone()[0]
                con.execute(
                    f"INSERT INTO {VERSION_TABLE} VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [int(cid), seed["id"], "初始化规则", None, json.dumps(after, ensure_ascii=False), "系统内置规则初始化", "系统初始化", now],
                )
        con.commit()
    finally:
        con.close()


def _row_to_rule(row: tuple) -> dict[str, Any]:
    return {
        "id": str(row[0]),
        "name": str(row[1] or ""),
        "risk": str(row[2] or "中"),
        "description": str(row[3] or ""),
        "advice": str(row[4] or ""),
        "sql": str(row[5] or ""),
        "enabled": bool(row[6]),
        "built_in": bool(row[7]),
        "version": int(row[8] or 1),
        "owner": str(row[9] or ""),
        "created_at": str(row[10] or ""),
        "updated_at": str(row[11] or ""),
    }


def list_rules(include_disabled: bool = True) -> list[dict[str, Any]]:
    ensure_rule_tables()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        sql = f"SELECT rule_id,name,risk,description,advice,sql,enabled,built_in,version,owner,created_at,updated_at FROM {RULE_TABLE}"
        if not include_disabled:
            sql += " WHERE enabled"
        rows = con.execute(sql).fetchall()
    finally:
        con.close()
    rules = [_row_to_rule(row) for row in rows]
    rules.sort(key=lambda r: _rule_sort_key(r["id"]))
    return rules


def load_rules(enabled_only: bool = True) -> list[dict[str, Any]]:
    return list_rules(include_disabled=not enabled_only)


def rule_signature(rules: list[dict[str, Any]] | None = None) -> str:
    if rules is None:
        rules = load_rules(enabled_only=True)
    payload = [
        {k: r.get(k) for k in ("id", "name", "risk", "description", "advice", "sql", "enabled", "version")}
        for r in rules
    ]
    return hashlib.sha1(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def get_rule(rule_id: str) -> dict[str, Any] | None:
    for rule in list_rules(include_disabled=True):
        if rule["id"] == rule_id:
            return rule
    return None


def rule_tables(sql: str) -> list[str]:
    """Tables referenced by a rule SQL (for display / association)."""
    try:
        roots = sqlglot.parse(sql or "", read="duckdb")
        names: set[str] = set()
        for root in roots:
            if root is None:
                continue
            ctes = {str(cte.alias_or_name) for cte in root.find_all(exp.CTE) if cte.alias_or_name}
            for t in root.find_all(exp.Table):
                if t.name and str(t.name) not in ctes:
                    names.add(str(t.name))
        return sorted(names)
    except Exception:
        return []


def validate_rule_sql(sql: str, max_preview_rows: int = 5) -> dict[str, Any]:
    """Validate a rule SQL using the same guard as data Q&A and dry-run it."""
    validate_sql(sql)
    df = execute_sql(sql, max_rows=max_preview_rows)
    return {
        "ok": True,
        "rows": int(len(df)),
        "truncated": bool(df.attrs.get("truncated")),
        "columns": [str(c) for c in df.columns],
        "preview": df,
        "tables": rule_tables(sql),
    }


def _clean_text(value: str, label: str, required: bool = False, max_len: int = 2000) -> str:
    text = (value or "").strip()
    if required and not text:
        raise ValueError(f"{label}不能为空。")
    if len(text) > max_len:
        raise ValueError(f"{label}不能超过 {max_len} 个字符。")
    return text


def _next_rule_id() -> str:
    nums = []
    for r in list_rules(include_disabled=True):
        m = re.match(r"^R(\d+)$", r["id"])
        if m:
            nums.append(int(m.group(1)))
    return f"R{max(nums, default=0) + 1}"


def _insert_version(con, rule_id: str, action: str, before: Any, after: Any, reason: str, operator: str) -> None:
    cid = con.execute("SELECT nextval('anomaly_rule_version_seq')").fetchone()[0]
    con.execute(
        f"INSERT INTO {VERSION_TABLE} VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            int(cid),
            rule_id,
            action,
            json.dumps(before, ensure_ascii=False) if before is not None else None,
            json.dumps(after, ensure_ascii=False) if after is not None else None,
            reason or "",
            operator or "系统管理员",
            _now(),
        ],
    )


def create_rule(name: str, risk: str, description: str, advice: str, sql: str, enabled: bool, operator: str, reason: str = "") -> dict[str, Any]:
    ensure_rule_tables()
    name = _clean_text(name, "规则名称", required=True, max_len=60)
    risk = risk if risk in RISK_LEVELS else "中"
    description = _clean_text(description, "规则说明", max_len=500)
    advice = _clean_text(advice, "核查建议", max_len=500)
    sql = _clean_text(sql, "规则 SQL", required=True, max_len=12000)
    operator = _clean_text(operator, "操作人", required=True, max_len=60)
    reason = _clean_text(reason, "变更说明", max_len=300) or "新增规则"
    validation = validate_rule_sql(sql)
    now = _now()
    rule_id = _next_rule_id()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"INSERT INTO {RULE_TABLE} VALUES (?, ?, ?, ?, ?, ?, ?, FALSE, 1, ?, ?, ?)",
            [rule_id, name, risk, description, advice, sql, bool(enabled), operator, now, now],
        )
        after = {
            "id": rule_id, "name": name, "risk": risk, "description": description, "advice": advice,
            "sql": sql, "enabled": bool(enabled), "built_in": False, "version": 1,
        }
        _insert_version(con, rule_id, "新增规则", None, after, reason, operator)
        con.commit()
    finally:
        con.close()
    return {"rule_id": rule_id, "validation": validation}


def update_rule(rule_id: str, name: str, risk: str, description: str, advice: str, sql: str, operator: str, reason: str = "") -> dict[str, Any]:
    ensure_rule_tables()
    before = get_rule(rule_id)
    if before is None:
        raise ValueError("规则不存在。")
    if before["built_in"]:
        raise ValueError("系统内置规则不支持直接修改；可以停用，或新增一条自定义规则。")
    name = _clean_text(name, "规则名称", required=True, max_len=60)
    risk = risk if risk in RISK_LEVELS else "中"
    description = _clean_text(description, "规则说明", max_len=500)
    advice = _clean_text(advice, "核查建议", max_len=500)
    sql = _clean_text(sql, "规则 SQL", required=True, max_len=12000)
    operator = _clean_text(operator, "操作人", required=True, max_len=60)
    reason = _clean_text(reason, "变更说明", max_len=300) or "修改规则"
    validation = validate_rule_sql(sql)
    version = int(before["version"]) + 1
    now = _now()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"UPDATE {RULE_TABLE} SET name=?, risk=?, description=?, advice=?, sql=?, version=?, owner=?, updated_at=? WHERE rule_id=?",
            [name, risk, description, advice, sql, version, operator, now, rule_id],
        )
        after = {**before, "name": name, "risk": risk, "description": description, "advice": advice, "sql": sql, "version": version, "owner": operator, "updated_at": now}
        _insert_version(con, rule_id, "修改规则", before, after, reason, operator)
        con.commit()
    finally:
        con.close()
    return {"rule_id": rule_id, "version": version, "validation": validation}


def set_rule_enabled(rule_id: str, enabled: bool, operator: str, reason: str = "") -> None:
    ensure_rule_tables()
    before = get_rule(rule_id)
    if before is None:
        raise ValueError("规则不存在。")
    operator = _clean_text(operator, "操作人", required=True, max_len=60)
    reason = _clean_text(reason, "变更说明", max_len=300) or ("启用规则" if enabled else "停用规则")
    now = _now()
    version = int(before["version"]) + 1
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"UPDATE {RULE_TABLE} SET enabled=?, version=?, owner=?, updated_at=? WHERE rule_id=?",
            [bool(enabled), version, operator, now, rule_id],
        )
        after = {**before, "enabled": bool(enabled), "version": version, "owner": operator, "updated_at": now}
        _insert_version(con, rule_id, "启用规则" if enabled else "停用规则", before, after, reason, operator)
        con.commit()
    finally:
        con.close()


def recent_rule_changes(limit: int = 30) -> pd.DataFrame:
    ensure_rule_tables()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        rows = con.execute(
            f"SELECT change_id, rule_id, action, before_json, after_json, reason, operator, created_at "
            f"FROM {VERSION_TABLE} ORDER BY change_id DESC LIMIT ?",
            [int(limit)],
        ).fetchall()
    finally:
        con.close()
    records = []
    for cid, rid, action, before_json, after_json, reason, operator, created_at in rows:
        name = ""
        try:
            obj = json.loads(after_json or before_json or "{}")
            name = obj.get("name") or ""
        except Exception:
            pass
        records.append({
            "编号": int(cid),
            "规则": f"{rid} · {name}".strip(" ·"),
            "动作": action,
            "变更说明": reason or "—",
            "操作人": operator or "—",
            "时间": str(created_at or ""),
        })
    return pd.DataFrame(records)


def audit_counts() -> dict[str, int]:
    rules = list_rules(include_disabled=True)
    return {
        "total": len(rules),
        "enabled": sum(1 for r in rules if r["enabled"]),
        "custom": sum(1 for r in rules if not r["built_in"]),
        "builtin": sum(1 for r in rules if r["built_in"]),
    }


def suggest_rule_sql(rule_name: str, rule_description: str, llm) -> str:
    """Draft a read-only rule SELECT from the live all-table schema (never saves it)."""
    from .live_schema import build_live_schema_text
    from .text2sql import extract_sql

    if not (rule_name or "").strip() or not (rule_description or "").strip():
        raise ValueError("请先填写规则名称和规则说明，再生成 SQL。")
    if llm is None or getattr(llm, "provider", "offline") == "offline":
        raise RuntimeError("当前为离线模式，无法生成规则 SQL。")
    schema = build_live_schema_text()
    prompt = """你是纪检监察数据规则 SQL 助手。根据当前 DuckDB 实时表结构，为给定规则需求生成一条只读 SELECT，作为“线索明细表”。
硬性要求：
1. 只输出一条 DuckDB SELECT（可以带 WITH）；不要生成 INSERT/UPDATE/DDL、文件函数或解释；
2. 只使用当前 schema 中存在的表和字段；跨表时使用显式 JOIN 与明确的 ON/USING 条件；
3. 优先使用同名字段关联提示；注意唯一/多行和 JOIN 放大行数，统计人数用 COUNT(DISTINCT 标识)；
4. 返回可用于人工核对的明细字段（如记录编号、人员/对象、金额、日期、账号等），不要只返回一个计数；
5. 明细查询最多 LIMIT 200；不要替用户假设未说明的时间范围；
6. 不要作违纪违法定性，只把符合规则的记录筛出来供人工核实。
只输出 SQL 本体。"""
    raw = llm.chat(
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": f"{schema}\n\n规则名称：{rule_name}\n规则说明：{rule_description}\n\n请输出 SQL：",
            },
        ],
        temperature=0.0,
        max_tokens=700,
        timeout=120,
    )
    return extract_sql(raw)
