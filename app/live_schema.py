"""实时读取 DuckDB 全库表/视图结构与可关联字段，供模型生成跨表 SQL。

设计原则：
- 表结构不落手工映射：每次请求从 `information_schema` 现读，新增表/字段会自动出现；
- 仅把可读的结构（表名、字段、类型、说明、同名关联提示）交给模型，不发送业务明细数据；
- 说明文字优先取数据库内 `data_dictionary`，缺失时从 `data_dictionary.md` 的标题补充。
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei.duckdb"
DICTIONARY_MD = ROOT / "data" / "processed" / "data_dictionary.md"

# Only presentation order — every table/view present in the database is still listed.
_PREFERRED_ORDER = [
    "procurement_projects",
    "persons",
    "benefit_payments",
    "benefit_payment_details",
    "vehicle_usage",
    "regulation_documents",
    "regulation_articles",
    "regulation_change_log",
    "regulation_content_updates",
    "data_dictionary",
]
_EXTRA_JOIN_KEYS = {"bank_account"}
# Internal rule-management tables remain readable, but are not used for same-name join inference
# (otherwise generic keys like change_id would falsely link rule versions with regulation changes).
_RELATION_EXCLUDE_TABLES = {
    "anomaly_rules", "anomaly_rule_versions", "schema_relations", "semantic_configs",
}


def _read_table_descriptions(con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    descriptions: dict[str, str] = {}
    try:
        rows = con.execute("SELECT table_name, description FROM data_dictionary").fetchall()
        descriptions.update({str(name): str(desc).strip() for name, desc in rows if name and desc})
    except Exception:
        pass
    if DICTIONARY_MD.exists():
        try:
            for line in DICTIONARY_MD.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^##\s+([A-Za-z_][A-Za-z0-9_]*)\s*（(.+?)）\s*$", line.strip())
                if m and m.group(1) not in descriptions:
                    descriptions[m.group(1)] = m.group(2).strip()
        except Exception:
            pass
    return descriptions


def load_live_schema(db_path: str | Path | None = None) -> dict[str, Any]:
    """读取当前数据库全部表/视图的实时结构。

    Returns a dict with: generated_at, table_count, signature, tables, relationships,
    confirmed_relations.

    `relationships` contains same-name *_id / bank_account columns shared by multiple objects;
    these are inferred candidates, not database-enforced foreign keys. `confirmed_relations`
    comes from the admin-reviewed `schema_relations` registry; it takes precedence in prompts.
    """
    path = Path(db_path or DB_PATH)
    con = duckdb.connect(str(path), read_only=True)
    try:
        try:
            con.execute("SET enable_external_access = false")
        except Exception:
            pass
        descriptions = _read_table_descriptions(con)
        table_rows = con.execute(
            "SELECT table_name, table_type FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_name NOT LIKE 'sqlite_%'"
        ).fetchall()
        col_rows = con.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'main' ORDER BY table_name, ordinal_position"
        ).fetchall()

        cols_by_table: dict[str, list[dict[str, str]]] = defaultdict(list)
        for table_name, column_name, data_type in col_rows:
            cols_by_table[str(table_name)].append({"name": str(column_name), "type": str(data_type)})

        names = [str(name) for name, _ in table_rows]
        ordered = [n for n in _PREFERRED_ORDER if n in names] + sorted(n for n in names if n not in _PREFERRED_ORDER)
        kind_by_name = {str(name): str(kind) for name, kind in table_rows}

        def _qident(name: str) -> str:
            return '"' + name.replace('"', '""') + '"'

        row_counts: dict[str, int] = {}
        for name in names:
            try:
                row_counts[name] = int(con.execute(f"SELECT COUNT(*) FROM {_qident(name)}").fetchone()[0])
            except Exception:
                row_counts[name] = -1

        by_col: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for tname in ordered:
            if tname in _RELATION_EXCLUDE_TABLES:
                continue
            for col in cols_by_table.get(tname, []):
                cname = col["name"]
                if cname.endswith("_id") or cname in _EXTRA_JOIN_KEYS:
                    by_col[cname].append((tname, cname))

        relation_stats: dict[str, dict[str, tuple[int, int]]] = {}
        for col, pairs in by_col.items():
            if len(pairs) < 2:
                continue
            for tname, cname in pairs:
                key = f"{tname}.{cname}"
                try:
                    distinct_n = int(con.execute(
                        f"SELECT COUNT(DISTINCT {_qident(cname)}) FROM {_qident(tname)}"
                    ).fetchone()[0])
                except Exception:
                    distinct_n = -1
                relation_stats.setdefault(col, {})[key] = (row_counts.get(tname, -1), distinct_n)

        confirmed_relations: list[dict[str, Any]] = []
        try:
            rows = con.execute(
                "SELECT relation_id, left_table, left_column, right_table, right_column, "
                "relation_type, description, source, confidence, evidence "
                "FROM schema_relations WHERE enabled ORDER BY relation_id"
            ).fetchall()
            _available = {
                n: {c["name"] for c in cols_by_table.get(n, [])} for n in names
            }
            for row in rows:
                rid, lt, lc, rt, rc, rtype, desc, source, conf, evidence = row
                if lt in _available and lc in _available[lt] and rt in _available and rc in _available[rt]:
                    confirmed_relations.append({
                        "relation_id": str(rid), "left_table": str(lt), "left_column": str(lc),
                        "right_table": str(rt), "right_column": str(rc), "relation_type": str(rtype),
                        "description": str(desc or ""), "source": str(source or ""),
                        "confidence": float(conf or 0), "evidence": str(evidence or ""),
                    })
        except Exception:
            confirmed_relations = []
    finally:
        con.close()

    tables = [
        {
            "name": name,
            "kind": kind_by_name.get(name, "BASE TABLE"),
            "description": descriptions.get(name, ""),
            "row_count": row_counts.get(name, -1),
            "columns": cols_by_table.get(name, []),
        }
        for name in ordered
    ]
    relationships = []
    for col, pairs in sorted(by_col.items()):
        if len(pairs) < 2:
            continue
        refs = []
        for tname, cname in pairs:
            ref = f"{tname}.{cname}"
            rows, distinct_n = relation_stats.get(col, {}).get(ref, (-1, -1))
            refs.append({
                "ref": ref,
                "rows": rows,
                "distinct": distinct_n,
                "unique": bool(rows >= 0 and distinct_n == rows),
            })
        relationships.append({"column": col, "refs": refs})

    signature = hashlib.sha1(
        json.dumps(
            {"tables": [(t["name"], [(c["name"], c["type"]) for c in t["columns"]]) for t in tables]},
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "table_count": len(tables),
        "signature": signature,
        "tables": tables,
        "relationships": relationships,
        "confirmed_relations": confirmed_relations,
    }


def render_schema_text(meta: dict[str, Any]) -> str:
    """Render live metadata as a compact prompt section for the SQL model."""
    lines = [
        f"当前 DuckDB 全部表和视图（实时读取于 {meta['generated_at']}，共 {meta['table_count']} 个；只读）："
    ]
    for i, table in enumerate(meta["tables"], start=1):
        kind = "视图" if table["kind"] == "VIEW" else "表"
        desc = f"：{table['description']}" if table.get("description") else ""
        rows = table.get("row_count", -1)
        row_text = f"，{rows} 行" if rows >= 0 else ""
        lines.append(f"{i}. {table['name']}（{kind}{desc}{row_text}）")
        if table["columns"]:
            lines.append("   字段：" + "、".join(f"{c['name']} {c['type']}" for c in table["columns"]))
    confirmed = meta.get("confirmed_relations") or []
    if confirmed:
        lines.append("")
        lines.append("管理员已确认的关联关系（来自关系注册表；请优先按这些字段做 JOIN）：")
        for rel in confirmed:
            desc = f"；说明：{rel['description']}" if rel.get("description") else ""
            ev = f"；依据：{rel['evidence']}" if rel.get("evidence") else ""
            lines.append(
                f"- {rel['left_table']}.{rel['left_column']} → {rel['right_table']}.{rel['right_column']}"
                f"（{rel['relation_type']}，已确认{ev}{desc}）"
            )
        lines.append("提示：已确认关系也要注意粒度；N:1 / N:M 连接会放大行数，聚合前先确认基数。")
    if meta["relationships"]:
        lines.append("")
        lines.append("可参考的同名字段关联（系统按当前结构自动推断，不一定是数据库外键约束；请结合语义确认后使用；如与“已确认关联”冲突，以已确认关联为准）：")
        for rel in meta["relationships"]:
            refs = []
            for r in rel["refs"]:
                label = r["ref"] + ("（唯一）" if r.get("unique") else "（多行）")
                refs.append(label)
            lines.append(f"- {rel['column']}：" + "、".join(refs))
        lines.append("提示：一对多/多对多 JOIN 会放大行数。统计实体数量请用 COUNT(DISTINCT 关联键)，不要把 COUNT(*) 当人数；必要时先聚合或使用 EXISTS。")
    lines.extend(
        [
            "",
            "SQL 要求：",
            "- 只生成一条 DuckDB SELECT（可带 WITH）；不要写入/DDL/文件函数；",
            "- 只能使用上面当前存在的表与字段；涉及多表时请显式写 JOIN 及 ON/USING 条件；",
            "- 数据未指定时间范围时不要擅自假设；金额单位：procurement_projects.budget_wan 为万元，benefit_payments.amount 为元；",
            "- 聚合结果给出清晰别名，排序时考虑 NULL；明细查询加 LIMIT；",
            "- 只输出 SQL 本体，不要 Markdown 代码围栏，不要解释。",
        ]
    )
    return "\n".join(lines)


def build_live_schema_text(db_path: str | Path | None = None) -> str:
    return render_schema_text(load_live_schema(db_path))
