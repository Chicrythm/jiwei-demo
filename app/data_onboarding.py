"""通用数据表接入：CSV → DuckDB → 数据资产目录 → 关联候选/注册 → 语义草稿。

这一层只负责把新表“接进来”并给出可审阅的配置草稿：
- 结构以实时 information_schema 为准，不写手工 schema 映射；
- 关系推荐是候选，管理员确认后才写入 `schema_relations`；
- 语义配置先生成 YAML 草稿，管理员校验、试跑并发布后才进入指标口径。
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import yaml

from .catalog import get_dataset, load_catalog, upsert_dataset
from .live_schema import DB_PATH, load_live_schema
from .semantic import LAYER_PATH, load_layer
from .text2sql import execute_sql, validate_sql

ROOT = Path(__file__).resolve().parents[1]
EXT_DIR = ROOT / "data" / "semantic" / "extensions"
SEM_VERSION_DIR = ROOT / "data" / "semantic" / "versions"
SAMPLE_CSV = ROOT / "data" / "raw" / "samples" / "project_budget.csv"
DICT_MD = ROOT / "data" / "processed" / "data_dictionary.md"
AUDIT_LOG = ROOT / "data" / "processed" / "onboarding_log.jsonl"

REL_TABLE = "schema_relations"
SEM_TABLE = "semantic_configs"
INTERNAL_TABLES = {
    "anomaly_rules",
    "anomaly_rule_versions",
    "schema_relations",
    "semantic_configs",
    "data_dictionary",
}
_BASE_DOMAIN_LABELS = {"benefit": "惠民补贴", "procurement": "政府采购", "vehicle": "公务用车"}
_TABLE_RE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
_COL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_KEYLIKE_RE = re.compile(r"(^id$|_id$|^code$|_code$|_no$|^no$|^key$|_key$)")
_SKIP_EXACT_NAMES = {
    "name", "title", "status", "type", "note", "remark", "remarks", "description",
    "amount", "date", "month", "year", "value", "count", "approver", "driver",
    "operator", "purpose", "destination", "reason",
}
_NEVER_REL_TABLES = INTERNAL_TABLES | {"benefit_payment_details", "regulation_content_updates"}
_FIELD_LABEL_HINTS = {
    "dept": "部门", "department": "部门", "project": "项目", "budget": "预算",
    "wan": "万元", "month": "月份", "year": "年份", "date": "日期",
    "owner": "负责人", "person": "人员", "name": "名称", "amount": "金额",
    "count": "数量", "note": "备注", "code": "编码", "id": "编号",
    "total": "合计", "expense": "支出", "income": "收入", "village": "村",
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _qident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def _audit(event: str, **payload: Any) -> None:
    try:
        AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"time": _now(), "event": event, **payload}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _fmt(value: Any, limit: int = 36) -> str:
    text = str(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _guess_label(col: str) -> str:
    tokens = [t for t in re.split(r"[_\W]+", str(col).lower()) if t]
    zh = [_FIELD_LABEL_HINTS.get(t, t) for t in tokens]
    return "".join(zh) if any(t in _FIELD_LABEL_HINTS for t in tokens) else str(col)


def _slug(text: str, fallback: str = "item") -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", (text or "").lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    if not s or s[0].isdigit():
        s = fallback + "_" + s
    return s[:60] or fallback


# ---------------------------------------------------------------------------
# DuckDB 配置表
# ---------------------------------------------------------------------------
def ensure_onboarding_tables() -> None:
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {REL_TABLE} (
                relation_id VARCHAR PRIMARY KEY,
                left_table VARCHAR NOT NULL,
                left_column VARCHAR NOT NULL,
                right_table VARCHAR NOT NULL,
                right_column VARCHAR NOT NULL,
                relation_type VARCHAR NOT NULL,
                description VARCHAR,
                source VARCHAR,
                confidence DOUBLE,
                evidence VARCHAR,
                enabled BOOLEAN NOT NULL DEFAULT TRUE,
                version INTEGER NOT NULL DEFAULT 1,
                created_by VARCHAR,
                updated_by VARCHAR,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        con.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SEM_TABLE} (
                domain_id VARCHAR PRIMARY KEY,
                label VARCHAR,
                table_name VARCHAR,
                file_path VARCHAR,
                version INTEGER NOT NULL DEFAULT 1,
                updated_by VARCHAR,
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
            """
        )
        con.commit()
    finally:
        con.close()


# ---------------------------------------------------------------------------
# 新表接入：CSV/DataFrame → DuckDB → 数据资产目录 → 数据字典
# ---------------------------------------------------------------------------
def load_sample_csv() -> pd.DataFrame:
    return pd.read_csv(SAMPLE_CSV, dtype=str, keep_default_na=False)


def read_csv_bytes(data: bytes, encoding: str = "utf-8-sig") -> pd.DataFrame:
    if not data:
        raise ValueError("CSV 文件为空。")
    try:
        return pd.read_csv(io.BytesIO(data), encoding=encoding)
    except UnicodeDecodeError:
        return pd.read_csv(io.BytesIO(data), encoding="gbk")


def normalize_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Validate and lightly type-normalize an uploaded table."""
    if df is None or df.empty:
        raise ValueError("数据表没有记录，无法接入。")
    if len(df) > 50000:
        raise ValueError("单次最多接入 50,000 行；请拆分后再接入。")
    if len(df.columns) > 80:
        raise ValueError("数据表最多 80 个字段；请精简后再接入。")
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    if any(not c for c in out.columns):
        raise ValueError("CSV 存在空列名，请为每列填写名称。")
    if len(set(out.columns)) != len(out.columns):
        raise ValueError("CSV 存在重复列名，请先重命名。")
    bad_cols = [c for c in out.columns if not _COL_RE.match(c)]
    if bad_cols:
        raise ValueError("列名只支持英文字母、数字和下划线，且不能以数字开头：" + "、".join(bad_cols[:5]))
    notes: list[str] = []
    empty_cols = [c for c in out.columns if out[c].isna().all()]
    if empty_cols:
        out = out.drop(columns=empty_cols)
        notes.append("已忽略全空列：" + "、".join(empty_cols))
    if out.empty or not len(out.columns):
        raise ValueError("去除全空列后没有可用字段。")
    for col in list(out.columns):
        s = out[col]
        if s.dtype == object or str(s.dtype).startswith("string"):
            vals = s.dropna().astype(str).str.strip()
            if vals.empty:
                continue
            # YYYY-MM is kept as a string so it can be used directly as a month dimension.
            if "month" in col.lower() and vals.str.match(r"^\d{4}-(0[1-9]|1[0-2])$").mean() >= 0.95:
                out[col] = s.astype(str).str.strip().replace({"nan": None})
                continue
            date_like = vals.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T].*)?$").mean()
            if date_like >= 0.8 or any(h in col.lower() for h in ("date", "日期")):
                parsed = pd.to_datetime(s, errors="coerce")
                if parsed.notna().sum() and parsed.notna().mean() >= 0.8:
                    out[col] = parsed
                    notes.append(f"已识别日期字段：{col}")
    return out, notes


def profile_dataframe(df: pd.DataFrame) -> list[dict[str, Any]]:
    return _column_profile_from_df(df)


def _column_profile_from_df(df: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for c in df.columns:
        s = df[c]
        vals = s.dropna()
        samples = []
        for v in vals.astype(str).head(8).tolist():
            if v not in samples:
                samples.append(v)
        rows.append({
            "字段": c,
            "推断类型": _pretty_dtype(s),
            "非空数": int(s.notna().sum()),
            "去重数": int(vals.nunique()),
            "示例值": "、".join(_fmt(v, 24) for v in samples[:3]),
        })
    return rows


def _pretty_dtype(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s):
        return "布尔"
    if pd.api.types.is_integer_dtype(s):
        return "整数"
    if pd.api.types.is_float_dtype(s):
        return "数值"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "日期时间"
    return "文本"


def create_table_from_dataframe(
    df: pd.DataFrame,
    table_name: str,
    display_name: str,
    description: str = "",
    sensitivity: str = "内部",
    source: str = "数据接入（CSV）",
    use: str = "数据问答",
    operator: str = "系统管理员",
    field_labels: dict[str, str] | None = None,
) -> dict[str, Any]:
    ensure_onboarding_tables()
    table_name = (table_name or "").strip()
    display_name = (display_name or "").strip() or table_name
    if not _TABLE_RE.match(table_name):
        raise ValueError("表名需为 3–41 位小写字母/数字/下划线，且以字母开头（例如 project_budget）。")
    if table_name in INTERNAL_TABLES or table_name.startswith("sqlite_"):
        raise ValueError("表名与系统内部表冲突，请更换表名。")
    if sensitivity not in ("公开", "内部"):
        sensitivity = "内部"
    clean, notes = normalize_dataframe(df)
    meta = load_live_schema()
    if any(t["name"] == table_name for t in meta["tables"]):
        raise ValueError(f"数据表 {table_name} 已存在；接入向导只创建新表，避免覆盖已有数据。")

    con = duckdb.connect(str(DB_PATH))
    try:
        con.register("df_new_table", clean)
        con.execute(f"CREATE TABLE {_qident(table_name)} AS SELECT * FROM df_new_table")
        con.unregister("df_new_table")
    except Exception:
        try:
            con.execute(f"DROP TABLE IF EXISTS {_qident(table_name)}")
        except Exception:
            pass
        raise
    finally:
        con.close()

    rows = int(len(clean))
    quality = f"{len(clean.columns)} 个字段；{rows} 条；来源：{source}"
    labels = {c: (field_labels or {}).get(c, "").strip() for c in clean.columns}
    ds = {
        "id": table_name,
        "name": display_name,
        "kind": "业务数据",
        "source": source,
        "records": rows,
        "unit": "条",
        "sensitivity": sensitivity,
        "status": "已接入",
        "owner": operator,
        "updated_at": datetime.now().strftime("%Y-%m-%d"),
        "quality": quality,
        "fields": list(clean.columns),
        "use": use or "数据问答",
        "description": (description or "").strip(),
        "field_labels": {k: v for k, v in labels.items() if v},
    }
    upsert_dataset(ds)
    _append_dictionary(table_name, display_name, description, clean, labels)
    _audit("table_created", table=table_name, rows=rows, columns=list(clean.columns), operator=operator)
    return {
        "table_name": table_name,
        "rows": rows,
        "columns": list(clean.columns),
        "dtypes": {c: _pretty_dtype(clean[c]) for c in clean.columns},
        "notes": notes,
        "profile": _column_profile_from_df(clean),
        "dataset": ds,
    }


def _append_dictionary(table_name: str, display_name: str, description: str, df: pd.DataFrame, labels: dict[str, str]) -> None:
    lines = [f"## {table_name}（{display_name}）"]
    if description:
        lines.append(description.strip())
    for c in df.columns:
        label = labels.get(c, "")
        prefix = f"{label}：" if label else ""
        lines.append(f"- `{c}`：{prefix}{_pretty_dtype(df[c])}；非空 {int(df[c].notna().sum())}；去重 {int(df[c].dropna().nunique())}")
    block = "\n".join(lines) + "\n"
    try:
        if DICT_MD.exists():
            existing = DICT_MD.read_text(encoding="utf-8")
            if f"## {table_name}（" in existing:
                raise ValueError("数据字典已存在同名标题")
            DICT_MD.write_text(existing.rstrip() + "\n\n" + block, encoding="utf-8")
    except Exception:
        pass
    try:
        con = duckdb.connect(str(DB_PATH))
        try:
            con.execute("DELETE FROM data_dictionary WHERE table_name = ?", [table_name])
            con.execute(
                "INSERT INTO data_dictionary (table_name, description, columns) VALUES (?, ?, ?)",
                [table_name, description or display_name, "；".join(f"{c}：{labels.get(c, _guess_label(c))}" for c in df.columns)],
            )
            con.commit()
        finally:
            con.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 关系注册表与推荐
# ---------------------------------------------------------------------------
def _relation_key(lt: str, lc: str, rt: str, rc: str) -> tuple[str, str, str, str]:
    a = (lt.lower(), lc.lower(), rt.lower(), rc.lower())
    return min(a, a[2:] + a[:2])


def list_relations(enabled_only: bool = False) -> list[dict[str, Any]]:
    ensure_onboarding_tables()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        sql = (
            f"SELECT relation_id,left_table,left_column,right_table,right_column,relation_type,"
            f"description,source,confidence,evidence,enabled,version,created_by,updated_by,created_at,updated_at "
            f"FROM {REL_TABLE}"
        )
        if enabled_only:
            sql += " WHERE enabled"
        sql += " ORDER BY relation_id"
        rows = con.execute(sql).fetchall()
    finally:
        con.close()
    out = []
    for row in rows:
        out.append({
            "relation_id": str(row[0]), "left_table": str(row[1]), "left_column": str(row[2]),
            "right_table": str(row[3]), "right_column": str(row[4]), "relation_type": str(row[5]),
            "description": str(row[6] or ""), "source": str(row[7] or ""), "confidence": float(row[8] or 0),
            "evidence": str(row[9] or ""), "enabled": bool(row[10]), "version": int(row[11] or 1),
            "created_by": str(row[12] or ""), "updated_by": str(row[13] or ""),
            "created_at": str(row[14] or ""), "updated_at": str(row[15] or ""),
        })
    return out


def _next_relation_id() -> str:
    nums = []
    for r in list_relations(enabled_only=False):
        m = re.match(r"^REL(\d+)$", r["relation_id"])
        if m:
            nums.append(int(m.group(1)))
    return f"REL{max(nums, default=0) + 1:04d}"


def _table_columns_map(meta: dict[str, Any] | None = None) -> dict[str, dict[str, str]]:
    meta = meta or load_live_schema()
    return {t["name"]: {c["name"]: c["type"] for c in t["columns"]} for t in meta["tables"]}


def _q_table_meta(table_name: str) -> dict[str, Any]:
    meta = load_live_schema()
    for t in meta["tables"]:
        if t["name"] == table_name:
            return t
    raise ValueError(f"数据表不存在：{table_name}")


def _col_stats(con, table: str, col: str) -> tuple[int, int, int]:
    row = con.execute(
        f"SELECT COUNT(*), COUNT({_qident(col)}), COUNT(DISTINCT {_qident(col)}) FROM {_qident(table)}"
    ).fetchone()
    return int(row[0]), int(row[1]), int(row[2])


def _value_set(con, table: str, col: str, limit: int = 5000) -> set[str]:
    rows = con.execute(
        f"SELECT DISTINCT CAST({_qident(col)} AS VARCHAR) FROM {_qident(table)} "
        f"WHERE {_qident(col)} IS NOT NULL LIMIT {int(limit)}"
    ).fetchall()
    return {str(r[0]).strip() for r in rows if r[0] is not None and str(r[0]).strip() != ""}


def _is_keylike(col: str) -> bool:
    return bool(_KEYLIKE_RE.search((col or "").lower()))


def _shared_name_tokens(lcol: str, rcol: str) -> set[str]:
    ignore = {"id", "code", "no", "key", "cd"}
    lt = {t for t in re.split(r"[_\W]+", (lcol or "").lower()) if len(t) >= 3 and t not in ignore}
    rt = {t for t in re.split(r"[_\W]+", (rcol or "").lower()) if len(t) >= 3 and t not in ignore}
    return lt & rt


def _relation_type(con, lt: str, lc: str, rt: str, rc: str) -> tuple[str, str]:
    lr, ln, ld = _col_stats(con, lt, lc)
    rr, rn, rd = _col_stats(con, rt, rc)
    lu = lr > 0 and ld == lr
    ru = rr > 0 and rd == rr
    if lu and ru:
        rtype = "1:1"
    elif lu and not ru:
        rtype = "1:N"
    elif ru and not lu:
        rtype = "N:1"
    else:
        rtype = "N:M"
    ev = f"左 {lr} 行/{ld} 去重{'（唯一）' if lu else ''}，右 {rr} 行/{rd} 去重{'（唯一）' if ru else ''}"
    return rtype, ev


def add_relation(
    left_table: str,
    left_column: str,
    right_table: str,
    right_column: str,
    relation_type: str | None = None,
    description: str = "",
    source: str = "人工确认",
    confidence: float = 1.0,
    evidence: str = "",
    operator: str = "系统管理员",
) -> str:
    ensure_onboarding_tables()
    cols = _table_columns_map()
    if left_table not in cols or right_table not in cols:
        raise ValueError("关联的表不存在。")
    if left_column not in cols[left_table] or right_column not in cols[right_table]:
        raise ValueError("关联的字段不存在。")
    if left_table == right_table:
        raise ValueError("暂不支持同一张表内部的关联。")
    for r in list_relations(enabled_only=False):
        if _relation_key(r["left_table"], r["left_column"], r["right_table"], r["right_column"]) == _relation_key(left_table, left_column, right_table, right_column):
            raise ValueError("这条关联关系已存在。")
    if relation_type not in {"1:1", "1:N", "N:1", "N:M"}:
        con = duckdb.connect(str(DB_PATH), read_only=True)
        try:
            relation_type, auto_ev = _relation_type(con, left_table, left_column, right_table, right_column)
        finally:
            con.close()
        evidence = evidence or auto_ev
    now = _now()
    rid = _next_relation_id()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"INSERT INTO {REL_TABLE} VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, TRUE, 1, ?, ?, ?, ?)",
            [rid, left_table, left_column, right_table, right_column, relation_type, description or "管理员确认的关联关系", source, float(confidence), evidence, operator, operator, now, now],
        )
        con.commit()
    finally:
        con.close()
    _audit("relation_added", relation_id=rid, left=f"{left_table}.{left_column}", right=f"{right_table}.{right_column}", source=source, operator=operator)
    return rid


def set_relation_enabled(relation_id: str, enabled: bool, operator: str = "系统管理员") -> None:
    ensure_onboarding_tables()
    current = next((r for r in list_relations(enabled_only=False) if r["relation_id"] == relation_id), None)
    if current is None:
        raise ValueError("关联关系不存在。")
    now = _now()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"UPDATE {REL_TABLE} SET enabled=?, version=version+1, updated_by=?, updated_at=? WHERE relation_id=?",
            [bool(enabled), operator, now, relation_id],
        )
        con.commit()
    finally:
        con.close()
    _audit("relation_toggled", relation_id=relation_id, enabled=bool(enabled), operator=operator)


def _candidate_conf(shared_tokens: set[str], same_name: bool, same_name_key: bool, key_pair: bool, max_cov: float, target_unique: bool) -> float:
    score = 0.42 + 0.28 * max_cov
    if same_name_key:
        score += 0.18
    elif same_name:
        score += 0.10
    elif shared_tokens:
        score += 0.10
    elif key_pair:
        score += 0.05
    if target_unique:
        score += 0.05
    return round(min(0.98, score), 2)


def suggest_relations(table_name: str, limit: int = 20) -> list[dict[str, Any]]:
    """Suggest join relations from `table_name` to existing base tables.

    Signals: same-name key, shared name token, and key-like value overlap. Candidate only;
    must be confirmed by an admin before it enters `schema_relations`.
    """
    ensure_onboarding_tables()
    meta = load_live_schema()
    tables = {t["name"]: t for t in meta["tables"]}
    if table_name not in tables:
        raise ValueError("数据表不存在。")
    if table_name in _NEVER_REL_TABLES:
        return []
    existing = {_relation_key(r["left_table"], r["left_column"], r["right_table"], r["right_column"]) for r in list_relations(enabled_only=False)}
    left_cols = tables[table_name]["columns"]
    candidates: list[dict[str, Any]] = []
    _value_cache: dict[tuple[str, str], set[str]] = {}
    _stats_cache: dict[tuple[str, str], tuple[int, int, int]] = {}

    def _vset(tbl: str, cl: str) -> set[str]:
        key = (tbl, cl)
        if key not in _value_cache:
            _value_cache[key] = _value_set(con, tbl, cl)
        return _value_cache[key]

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        for rt, tmeta in tables.items():
            if rt == table_name or rt in _NEVER_REL_TABLES or tmeta["kind"] != "BASE TABLE":
                continue
            right_cols = tmeta["columns"]
            for lcol in left_cols:
                lname = lcol["name"]
                for rcol in right_cols:
                    rname = rcol["name"]
                    if _relation_key(table_name, lname, rt, rname) in existing:
                        continue
                    same_name = lname.lower() == rname.lower()
                    shared = _shared_name_tokens(lname, rname)
                    key_pair = _is_keylike(lname) and _is_keylike(rname)
                    if same_name:
                        if lname.lower() in _SKIP_EXACT_NAMES:
                            continue
                        if not (_is_keylike(lname) or lname.lower() in {"bank_account", "village", "project"}):
                            # allow exact non-key names only when value overlap will confirm it
                            pass
                    elif not (shared or key_pair):
                        continue
                    lset = _vset(table_name, lname)
                    rset = _vset(rt, rname)
                    inter = lset & rset
                    if not inter:
                        continue
                    lcov = len(inter) / len(lset) if lset else 0.0
                    rcov = len(inter) / len(rset) if rset else 0.0
                    max_cov = max(lcov, rcov)
                    if max_cov < 0.5:
                        continue
                    rtype, r_ev = _relation_type(con, table_name, lname, rt, rname)
                    target_unique = r_ev.endswith("（唯一）")
                    conf = _candidate_conf(shared, same_name, same_name and _is_keylike(lname), key_pair, max_cov, target_unique)
                    name_ev = "同名字段" if same_name else (f"字段名相近：{'/'.join(sorted(shared))}" if shared else "键值类型相近")
                    evidence = f"{name_ev}；值重叠 {len(inter)}/{len(lset)}（新表侧 {lcov:.0%}，目标侧 {rcov:.0%}）；{r_ev}"
                    candidates.append({
                        "pair_key": f"{table_name}.{lname}→{rt}.{rname}",
                        "left_table": table_name, "left_column": lname,
                        "right_table": rt, "right_column": rname,
                        "relation_type": rtype, "confidence": conf,
                        "source": "自动候选", "evidence": evidence,
                        "description": f"{table_name}.{lname} 关联 {rt}.{rname}（{name_ev}，{rtype}）",
                    })
    finally:
        con.close()
    candidates.sort(key=lambda c: (-c["confidence"], c["right_table"], c["right_column"]))
    return candidates[:limit]


def confirm_relation_candidates(candidates: list[dict[str, Any]], operator: str = "系统管理员") -> tuple[list[str], list[str]]:
    saved, skipped = [], []
    for c in candidates:
        try:
            rid = add_relation(
                c["left_table"], c["left_column"], c["right_table"], c["right_column"],
                relation_type=c.get("relation_type"), description=c.get("description") or "",
                source="自动候选（已确认）", confidence=float(c.get("confidence", 0.8)),
                evidence=c.get("evidence") or "", operator=operator,
            )
            saved.append(rid)
        except Exception as exc:
            skipped.append(f"{c.get('left_table')}.{c.get('left_column')}→{c.get('right_table')}.{c.get('right_column')}：{exc}")
    return saved, skipped


# ---------------------------------------------------------------------------
# 语义层草稿、校验、发布
# ---------------------------------------------------------------------------
def _extension_entries() -> dict[str, dict[str, Any]]:
    """Read extension YAML files (not base layer) and map domain -> metadata."""
    out: dict[str, dict[str, Any]] = {}
    if not EXT_DIR.exists():
        return out
    for path in sorted(EXT_DIR.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for domain_id, dom in (data.get("domains") or {}).items():
                if isinstance(dom, dict):
                    out[str(domain_id)] = {
                        "domain_id": str(domain_id), "data": dom,
                        "file": str(path), "file_name": path.name,
                    }
        except Exception:
            continue
    return out


def _base_domains() -> dict[str, Any]:
    try:
        data = yaml.safe_load(LAYER_PATH.read_text(encoding="utf-8")) or {}
        return data.get("domains") or {}
    except Exception:
        return {}


def list_semantic_domains() -> list[dict[str, Any]]:
    """All domains visible to the semantic layer, base + extension, for management UI."""
    base = _base_domains()
    exts = _extension_entries()
    try:
        layer = load_layer()
        merged = layer.get("domains") or {}
    except Exception:
        merged = {}
    try:
        con = duckdb.connect(str(DB_PATH), read_only=True)
        try:
            meta_rows = con.execute(f"SELECT domain_id, version, updated_by, updated_at FROM {SEM_TABLE}").fetchall()
        except Exception:
            meta_rows = []
        finally:
            con.close()
    except Exception:
        meta_rows = []
    meta = {str(r[0]): {"version": int(r[1] or 1), "updated_by": str(r[2] or ""), "updated_at": str(r[3] or "")} for r in meta_rows}
    rows: list[dict[str, Any]] = []
    for domain_id, dom in merged.items():
        is_base = domain_id in base
        ext = exts.get(domain_id)
        m = meta.get(domain_id, {})
        rows.append({
            "domain_id": domain_id,
            "label": str(dom.get("label", domain_id)),
            "table": str(dom.get("table", "")),
            "metrics": len(dom.get("metrics") or {}),
            "dimensions": len(dom.get("dimensions") or {}),
            "filters": len(dom.get("filters") or {}),
            "source": "基础内置" if is_base else "扩展 YAML",
            "file": ext["file"] if ext else "",
            "editable": bool(ext is not None),
            "version": m.get("version", 1),
            "updated_by": m.get("updated_by", ""),
            "updated_at": m.get("updated_at", ""),
        })
    rows.sort(key=lambda r: (0 if r["editable"] else 1, r["domain_id"]))
    return rows


def semantic_config_for_table(table_name: str) -> dict[str, Any] | None:
    for e in _extension_entries().values():
        dom = e["data"]
        if str(dom.get("table", "")) == table_name:
            text = ""
            try:
                text = Path(e["file"]).read_text(encoding="utf-8")
            except Exception:
                pass
            return {"domain_id": e["domain_id"], "yaml_text": text, "label": dom.get("label", e["domain_id"]), "table": table_name}
    return None


def _type_family(dtype: str) -> str:
    t = (dtype or "").upper()
    if any(k in t for k in ("INT", "DOUBLE", "FLOAT", "DECIMAL", "REAL", "HUGEINT", "NUMERIC")):
        return "number"
    if "BOOL" in t:
        return "boolean"
    if any(k in t for k in ("DATE", "TIMESTAMP", "TIME")):
        return "date"
    return "string"


def _semantic_columns(table_name: str) -> tuple[list[dict[str, str]], dict[str, tuple[int, int, int]]]:
    meta = _q_table_meta(table_name)
    cols = [{"name": c["name"], "type": c["type"]} for c in meta["columns"]]
    stats: dict[str, tuple[int, int, int]] = {}
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        for c in cols:
            try:
                stats[c["name"]] = _col_stats(con, table_name, c["name"])
            except Exception:
                stats[c["name"]] = (0, 0, 0)
    finally:
        con.close()
    return cols, stats


def suggest_semantic_draft(
    table_name: str,
    display_name: str | None = None,
    description: str | None = None,
    field_labels: dict[str, str] | None = None,
    domain_id: str | None = None,
) -> str:
    """Generate a reviewable semantic-layer draft for a table (not saved)."""
    cols, stats = _semantic_columns(table_name)
    ds = get_dataset(table_name) or {}
    display_name = display_name or ds.get("name") or table_name
    description = description or ds.get("description") or ds.get("use") or ""
    labels = {str(k): str(v).strip() for k, v in (ds.get("field_labels") or {}).items() if v}
    labels.update({str(k): str(v).strip() for k, v in (field_labels or {}).items() if v})
    domain = {
        "label": display_name,
        "table": table_name,
        "description": description or f"{display_name}（由数据接入向导生成的语义草稿，请核对指标与口径）",
        "metrics": {"record_count": {"label": "记录数", "expr": "COUNT(*)", "type": "integer"}},
        "dimensions": {},
        "filters": {},
    }
    used_metrics = set(domain["metrics"])
    used_dims: set[str] = set()
    used_filters: set[str] = set()

    def uid(base: str, used: set[str]) -> str:
        candidate = _slug(base) or "field"
        if candidate not in used:
            used.add(candidate)
            return candidate
        i = 2
        while f"{candidate}_{i}" in used:
            i += 1
        candidate = f"{candidate}_{i}"
        used.add(candidate)
        return candidate

    for c in cols:
        col = c["name"]
        typ = str(c["type"])
        fam = _type_family(typ)
        rows, nonnull, distinct = stats.get(col, (0, 0, 0))
        label = labels.get(col) or _guess_label(col)
        keylike = _is_keylike(col)
        col_l = col.lower()
        qcol = _qident(col)
        if fam == "number" and not keylike:
            mid = uid(col + "_sum", used_metrics)
            domain["metrics"][mid] = {"label": f"{label}合计", "expr": f"ROUND(SUM({qcol}), 2)", "type": "number"}
            mid = uid(col + "_avg", used_metrics)
            domain["metrics"][mid] = {"label": f"平均{label}", "expr": f"ROUND(AVG({qcol}), 2)", "type": "number"}
        elif fam == "boolean":
            did = uid(col, used_dims)
            domain["dimensions"][did] = {"label": label, "expr": qcol, "type": "boolean"}
            fid = uid(col, used_filters)
            domain["filters"][fid] = {"label": label, "expr": qcol, "type": "boolean"}
        elif fam == "date":
            did = uid(col + "_month", used_dims)
            mexpr = f"strftime('%Y-%m', {qcol})"
            domain["dimensions"][did] = {"label": f"{label}月份", "expr": mexpr, "type": "string"}
            fid = uid(col + "_month", used_filters)
            domain["filters"][fid] = {"label": f"{label}月份", "expr": mexpr, "type": "string"}
        else:  # string / unknown
            # YYYY-MM strings are treated as month dimensions; other low-cardinality text as dims/filters.
            if col_l.endswith("month") or col_l == "month":
                did = uid(col, used_dims)
                domain["dimensions"][did] = {"label": label, "expr": qcol, "type": "string"}
                fid = uid(col, used_filters)
                domain["filters"][fid] = {"label": label, "expr": qcol, "type": "string"}
            elif not keylike and 1 <= distinct <= 50 and rows > 0 and col_l not in {"note", "remark", "description", "title"}:
                did = uid(col, used_dims)
                domain["dimensions"][did] = {"label": label, "expr": qcol, "type": "string"}
                fid = uid(col, used_filters)
                domain["filters"][fid] = {"label": label, "expr": qcol, "type": "string"}
    _domain_id = (domain_id or table_name).strip()
    if not _ID_RE.match(_domain_id):
        raise ValueError("领域 ID 不合法；只支持小写字母、数字、下划线。")
    data = {"version": 1, "domains": {_domain_id: domain}}
    header = (
        f"# {display_name} · 语义层草稿\n"
        f"# 由数据接入向导根据表结构生成；请核对指标表达式、维度、筛选和口径后发布。\n"
        f"# 发布后，数据问答的“按指标口径查询/智能问答”会使用本领域。\n"
    )
    return header + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False, width=120)


def _test_semantic_expr(table: str, expr: str, label: str) -> None:
    sql = f"SELECT {expr} AS __probe FROM {_qident(table)} LIMIT 3"
    try:
        validate_sql(sql)
        execute_sql(sql, max_rows=3)
    except Exception as exc:
        raise ValueError(f"{label} 表达式无法执行：{exc}") from exc


def validate_semantic_yaml(yaml_text: str, domain_id: str | None = None, table_name: str | None = None) -> dict[str, Any]:
    """Validate schema + expressions; does not write anything."""
    if not (yaml_text or "").strip():
        raise ValueError("语义配置为空。")
    try:
        data = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML 解析失败：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("domains"), dict) or not data["domains"]:
        raise ValueError("语义配置必须包含非空的 domains 对象。")
    if domain_id is not None and domain_id not in data["domains"]:
        raise ValueError(f"YAML 中缺少领域 {domain_id}。")
    base = _base_domains()
    exts = _extension_entries()
    all_tables = {t["name"]: t for t in load_live_schema()["tables"]}
    warnings: list[str] = []
    checked_domains: list[dict[str, Any]] = []
    for did, dom in data["domains"].items():
        did = str(did)
        if not _ID_RE.match(did):
            raise ValueError(f"领域 ID 不合法：{did}（只支持小写字母、数字、下划线）")
        if did in base:
            raise ValueError(f"领域 {did} 属于基础内置语义层，不能在扩展配置中覆盖。")
        if did in exts and (domain_id is None or did != domain_id):
            # Allow validating an existing extension for its own table when no explicit domain_id
            # is supplied (the UI passes domain_id; callers may also validate the loaded YAML).
            _ext_table = str((exts[did].get("data") or {}).get("table", ""))
            _same_table = _ext_table and _ext_table == str(dom.get("table") or "")
            if not (domain_id is None and len(data["domains"]) == 1 and _same_table):
                raise ValueError(f"领域 {did} 已被扩展文件 {exts[did]['file_name']} 占用，请更换领域 ID。")
        if not isinstance(dom, dict):
            raise ValueError(f"领域 {did} 配置必须是对象。")
        table = str(dom.get("table") or "")
        if table not in all_tables:
            raise ValueError(f"领域 {did} 引用的表不存在：{table!r}")
        if table_name and table != table_name:
            raise ValueError(f"YAML 中表名 {table} 与当前选择的表 {table_name} 不一致。")
        metrics = dom.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            raise ValueError(f"领域 {did} 至少需要一个 metric。")
        for section in ("metrics", "dimensions", "filters"):
            items = dom.get(section) or {}
            if not isinstance(items, dict):
                raise ValueError(f"领域 {did} 的 {section} 必须是对象。")
            for key, spec in items.items():
                if not _ID_RE.match(str(key)):
                    raise ValueError(f"{did}.{section} 的 ID 不合法：{key!r}")
                if not isinstance(spec, dict):
                    raise ValueError(f"{did}.{section}.{key} 必须是对象。")
                label = str(spec.get("label") or "").strip()
                expr = str(spec.get("expr") or "").strip()
                if not label:
                    raise ValueError(f"{did}.{section}.{key} 缺少 label。")
                if not expr:
                    raise ValueError(f"{did}.{section}.{key} 缺少 expr。")
                _test_semantic_expr(table, expr, f"{did}.{section}.{key}（{label}）")
        for key in set((dom.get("metrics") or {})):
            if str(key) in (dom.get("dimensions") or {}):
                warnings.append(f"{did}：metrics 与 dimensions 同时使用 ID「{key}」；模型仍可区分，但建议避免重名。")
        checked_domains.append({
            "domain_id": did, "label": str(dom.get("label") or did), "table": table,
            "metrics": len(metrics), "dimensions": len(dom.get("dimensions") or {}),
            "filters": len(dom.get("filters") or {}),
        })
    return {"ok": True, "domains": checked_domains, "warnings": warnings}


def save_semantic_extension(yaml_text: str, domain_id: str, operator: str = "系统管理员", reason: str = "") -> dict[str, Any]:
    """Validate then publish an extension YAML; previous file version is archived."""
    ensure_onboarding_tables()
    validate_semantic_yaml(yaml_text, domain_id=domain_id)
    data = yaml.safe_load(yaml_text)
    dom = data["domains"][domain_id]
    table_name = str(dom.get("table") or "")
    label = str(dom.get("label") or domain_id)
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    path = EXT_DIR / f"{domain_id}.yaml"
    old_version = 0
    try:
        con = duckdb.connect(str(DB_PATH), read_only=True)
        try:
            row = con.execute(f"SELECT version FROM {SEM_TABLE} WHERE domain_id = ?", [domain_id]).fetchone()
            old_version = int(row[0]) if row else 0
        except Exception:
            old_version = 0
        finally:
            con.close()
    except Exception:
        old_version = 0
    old_text = path.read_text(encoding="utf-8") if path.exists() else ""
    if path.exists() and old_version == 0:
        old_version = 1
    if old_text:
        try:
            vdir = SEM_VERSION_DIR / domain_id
            vdir.mkdir(parents=True, exist_ok=True)
            (vdir / f"v{old_version}.yaml").write_text(old_text, encoding="utf-8")
        except Exception:
            pass
    new_version = old_version + 1 if path.exists() else 1
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml_text.rstrip() + "\n", encoding="utf-8")
    tmp.replace(path)
    now = _now()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(
            f"INSERT INTO {SEM_TABLE} (domain_id,label,table_name,file_path,version,updated_by,created_at,updated_at) "
            f"VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            f"ON CONFLICT (domain_id) DO UPDATE SET label=excluded.label, table_name=excluded.table_name, "
            f"file_path=excluded.file_path, version=excluded.version, updated_by=excluded.updated_by, updated_at=excluded.updated_at",
            [domain_id, label, table_name, str(path.relative_to(ROOT)), new_version, operator, now, now],
        )
        con.commit()
    finally:
        con.close()
    _audit("semantic_saved", domain=domain_id, table=table_name, version=new_version, reason=reason, operator=operator)
    return {"ok": True, "domain_id": domain_id, "table": table_name, "version": new_version, "metrics": len(dom.get("metrics") or {}), "dimensions": len(dom.get("dimensions") or {}), "filters": len(dom.get("filters") or {})}


def semantic_history(domain_id: str) -> list[dict[str, Any]]:
    """List archived versions for an extension domain (newest first)."""
    vdir = SEM_VERSION_DIR / domain_id
    if not vdir.exists():
        return []
    rows = []
    for p in sorted(vdir.glob("v*.yaml"), key=lambda x: int(re.sub(r"\D", "", x.stem) or 0), reverse=True):
        rows.append({"version": int(re.sub(r"\D", "", p.stem) or 0), "path": str(p), "yaml": p.read_text(encoding="utf-8")})
    return rows


def domain_ids_in_yaml(yaml_text: str) -> list[str]:
    try:
        data = yaml.safe_load(yaml_text) or {}
        return [str(k) for k in (data.get("domains") or {}).keys()]
    except Exception:
        return []
