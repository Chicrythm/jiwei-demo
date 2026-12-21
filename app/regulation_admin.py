"""法规内容维护：DuckDB 内容主库 + 版本记录 + BM25 检索索引重建。

产品边界：
- DuckDB 保存法规文档、法条与变更记录；管理台是唯一写入入口；
- `regulations.jsonl / regulations_meta.json` 是供 P1/P3 使用的物化检索索引，保存后自动重建；
- 不提供多用户审批、生效日期调度与 RBAC；这些属于正式内容运营系统的后续能力。
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from .activity import log_activity
from .catalog import load_catalog, save_catalog

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei_demo.duckdb"
REG_JSONL = ROOT / "data" / "processed" / "regulations.jsonl"
REG_META = ROOT / "data" / "processed" / "regulations_meta.json"
REG_FULLTEXT = ROOT / "data" / "processed" / "regulations_fulltext.txt"
DATA_DICT = ROOT / "data" / "processed" / "data_dictionary.md"

DOC_ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,49}$")
ARTICLE_NO_RE = re.compile(r"^第.{1,24}条$")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _connect(read_only: bool = False):
    return duckdb.connect(str(DB_PATH), read_only=read_only)


def _json_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _ensure_tables(con) -> None:
    con.execute("""
        CREATE TABLE IF NOT EXISTS regulation_documents (
            doc_id VARCHAR PRIMARY KEY,
            title VARCHAR NOT NULL,
            short_title VARCHAR NOT NULL,
            source_url VARCHAR,
            note VARCHAR,
            file VARCHAR,
            status VARCHAR DEFAULT 'active',
            version INTEGER DEFAULT 1,
            sort_order INTEGER DEFAULT 0,
            updated_at TIMESTAMP,
            updated_by VARCHAR
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS regulation_articles (
            article_id BIGINT PRIMARY KEY,
            doc_id VARCHAR NOT NULL,
            article_no VARCHAR NOT NULL,
            article_index INTEGER NOT NULL,
            text VARCHAR NOT NULL,
            status VARCHAR DEFAULT 'active',
            version INTEGER DEFAULT 1,
            updated_at TIMESTAMP,
            updated_by VARCHAR,
            UNIQUE (doc_id, article_no)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS regulation_change_log (
            change_id BIGINT PRIMARY KEY,
            record_type VARCHAR NOT NULL,
            doc_id VARCHAR,
            article_id BIGINT,
            article_no VARCHAR,
            action VARCHAR NOT NULL,
            before_json VARCHAR,
            after_json VARCHAR,
            reason VARCHAR,
            operator VARCHAR,
            created_at TIMESTAMP
        )
    """)
    con.execute("""
        CREATE OR REPLACE VIEW regulation_content_updates AS
        SELECT c.change_id,
               CAST(c.created_at AS TIMESTAMP) AS created_at,
               c.action,
               c.doc_id,
               d.short_title,
               c.article_id,
               c.article_no,
               c.reason,
               c.operator,
               COALESCE(json_extract_string(c.after_json, '$.text'), '') AS article_text,
               COALESCE(json_extract_string(c.before_json, '$.text'), '') AS before_text,
               COALESCE(json_extract_string(c.after_json, '$.status'), '') AS article_status
        FROM regulation_change_log c
        LEFT JOIN regulation_documents d ON d.doc_id = c.doc_id
        WHERE c.record_type = 'article'
    """)


def ensure_regulation_dictionary() -> None:
    """让 P2 的“数据表与口径说明”也包含法规内容三表与变更视图。"""
    marker = "## regulation_content_updates（法规内容变更视图）"
    if not DATA_DICT.exists():
        return
    text = DATA_DICT.read_text(encoding="utf-8")
    if marker in text:
        return
    section = (
        "\n## regulation_documents（法规内容主库）\n"
        "- `doc_id` 法规编码；`title` 全称；`short_title` 简称；`source_url` 来源；`note` 备注；`file` 原始快照文件\n"
        "- `status` active/retired；`version` 版本；`sort_order` 展示顺序；`updated_at` 更新时间；`updated_by` 操作人\n\n"
        "## regulation_articles（法条主记录）\n"
        "- `article_id` 法条 ID；`doc_id` 法规编码；`article_no` 条号；`article_index` 条序；`text` 条文正文\n"
        "- `status` active/retired；`version` 版本；`updated_at` 更新时间；`updated_by` 操作人；`UNIQUE(doc_id, article_no)`\n\n"
        "## regulation_change_log（法规变更记录）\n"
        "- `change_id` 变更编号；`record_type` system/article/document；`doc_id`；`article_id`；`article_no`\n"
        "- `action` 初始化法规库/新增法规/新增法条/修改法条/停用法条/恢复法条/回滚法条；`before_json` 旧值；`after_json` 新值；`reason` 变更说明；`operator` 操作人；`created_at` 时间\n\n"
        "## regulation_content_updates（法规内容变更视图）\n"
        "- `change_id`；`created_at`；`action`；`doc_id`；`short_title`；`article_id`；`article_no`；`reason`；`operator`\n"
        "- `article_text` 变更后条文（新增/修改后）；`before_text` 变更前条文；`article_status` 变更后状态\n"
        "- 说明：视图仅包含管理台维护产生的法条级变更；初始化导入的 827 条不计入“新增法条”。\n"
    )
    DATA_DICT.write_text(text.rstrip() + "\n" + section, encoding="utf-8")


def _seed_if_empty(con) -> bool:
    n_docs = con.execute("SELECT count(*) FROM regulation_documents").fetchone()[0]
    n_articles = con.execute("SELECT count(*) FROM regulation_articles").fetchone()[0]
    if n_docs or n_articles or not REG_JSONL.exists():
        return False

    records = [json.loads(line) for line in REG_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    meta = json.loads(REG_META.read_text(encoding="utf-8")) if REG_META.exists() else []
    meta_by_id = {m.get("doc_id"): m for m in meta}
    doc_order: list[str] = [m.get("doc_id") for m in meta if m.get("doc_id")]
    for r in records:
        if r.get("doc_id") and r["doc_id"] not in doc_order:
            doc_order.append(r["doc_id"])

    now = _now()
    con.execute("BEGIN TRANSACTION")
    try:
        doc_order_map = {doc_id: i for i, doc_id in enumerate(doc_order)}
        for doc_id, sort_order in doc_order_map.items():
            doc_recs = [r for r in records if r.get("doc_id") == doc_id]
            m = meta_by_id.get(doc_id, {})
            if not doc_recs and not m:
                continue
            first = doc_recs[0] if doc_recs else {}
            con.execute(
                """INSERT INTO regulation_documents
                   (doc_id, title, short_title, source_url, note, file, status, version, sort_order, updated_at, updated_by)
                   VALUES (?, ?, ?, ?, ?, ?, 'active', 1, ?, CAST(? AS TIMESTAMP), ?)""",
                [
                    doc_id,
                    m.get("title") or first.get("title") or doc_id,
                    m.get("short_title") or first.get("short_title") or doc_id,
                    m.get("source_url") or first.get("source_url") or "",
                    m.get("note") or "",
                    m.get("file") or "",
                    sort_order,
                    now,
                    "系统初始化",
                ],
            )
        aid = 0
        for doc_id in doc_order:
            for j, r in enumerate([x for x in records if x.get("doc_id") == doc_id], start=1):
                aid += 1
                con.execute(
                    """INSERT INTO regulation_articles
                       (article_id, doc_id, article_no, article_index, text, status, version, updated_at, updated_by)
                       VALUES (?, ?, ?, ?, ?, 'active', 1, CAST(? AS TIMESTAMP), ?)""",
                    [aid, doc_id, r.get("article_no") or f"第{j}条", int(r.get("article_index") or j), r.get("text") or "", now, "系统初始化"],
                )
        con.execute(
            """INSERT INTO regulation_change_log
               (change_id, record_type, doc_id, article_id, article_no, action, before_json, after_json, reason, operator, created_at)
               VALUES (1, 'system', NULL, NULL, NULL, '初始化法规库', NULL, ?, ?, '系统初始化', CAST(? AS TIMESTAMP))""",
            [
                json.dumps({"documents": len(doc_order), "articles": aid, "source": "data/processed/regulations.jsonl"}, ensure_ascii=False),
                "从现有法规检索索引导入内容主库",
                now,
            ],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return True


def ensure_regulation_schema(seed_from_index: bool = True) -> dict[str, Any]:
    """建表并在首次运行时从 regulations.jsonl 导入；幂等。"""
    con = _connect(read_only=False)
    try:
        _ensure_tables(con)
        seeded = _seed_if_empty(con) if seed_from_index else False
        stats = con.execute("""
            SELECT (SELECT count(*) FROM regulation_documents) AS documents,
                   (SELECT count(*) FROM regulation_articles) AS articles,
                   (SELECT count(*) FROM regulation_articles WHERE status = 'active') AS active_articles,
                   (SELECT count(*) FROM regulation_change_log) AS changes
        """).fetchdf().to_dict("records")[0]
        stats = {k: int(v) for k, v in stats.items()}
        stats["seeded"] = seeded
        return stats
    finally:
        con.close()


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def rebuild_regulation_index() -> dict[str, Any]:
    """从 DuckDB 内容主库重建 P1/P3 使用的 JSONL、meta 与全文。"""
    con = _connect(read_only=True)
    try:
        docs_df = con.execute("""
            SELECT doc_id, title, short_title, source_url, note, file, version, sort_order,
                   CAST(updated_at AS VARCHAR) AS updated_at
            FROM regulation_documents
            WHERE status = 'active'
            ORDER BY sort_order, doc_id
        """).fetchdf()
        art_df = con.execute("""
            SELECT a.doc_id, a.article_no, a.article_index, a.text
            FROM regulation_articles a
            JOIN regulation_documents d USING (doc_id)
            WHERE a.status = 'active' AND d.status = 'active'
            ORDER BY d.sort_order, a.article_index, a.article_id
        """).fetchdf()
    finally:
        con.close()

    docs = _json_records(docs_df)
    arts = _json_records(art_df)
    records: list[dict[str, Any]] = []
    by_doc: dict[str, dict[str, Any]] = {d["doc_id"]: d for d in docs}
    for a in arts:
        d = by_doc.get(a["doc_id"])
        if not d:
            continue
        records.append({
            "doc_id": a["doc_id"],
            "title": d["title"],
            "short_title": d["short_title"],
            "source_url": d["source_url"],
            "article_no": a["article_no"],
            "article_index": int(a["article_index"]),
            "text": a["text"],
        })

    meta: list[dict[str, Any]] = []
    for d in docs:
        recs = [r for r in records if r["doc_id"] == d["doc_id"]]
        meta.append({
            "doc_id": d["doc_id"],
            "title": d["title"],
            "short_title": d["short_title"],
            "source_url": d["source_url"],
            "note": d.get("note") or "",
            "file": d.get("file") or "",
            "n_articles": len(recs),
            "chars": sum(len(r["text"]) for r in recs),
            "version": int(d["version"]),
            "updated_at": d["updated_at"],
        })

    _atomic_write(REG_JSONL, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    _atomic_write(REG_META, json.dumps(meta, ensure_ascii=False, indent=2))
    _atomic_write(
        REG_FULLTEXT,
        "\n\n".join(f"【{r['short_title']}】{r['article_no']}\n{r['text']}" for r in records),
    )

    # 同步数据目录中的法规资产记录数 / 更新时间。
    catalog = load_catalog()
    for d in catalog.get("datasets", []):
        if d.get("id") == "regulations":
            d["records"] = len(records)
            d["updated_at"] = datetime.now().strftime("%Y-%m-%d")
            d["quality"] = "DuckDB 内容主库逐条管理；保存自动重建 BM25；原文快照可追溯"
            d["fields"] = ["doc_id", "title", "short_title", "source_url", "article_no", "article_index", "text"]
    save_catalog(catalog)
    ensure_regulation_dictionary()
    return {"articles": len(records), "documents": len(docs)}


def content_stats() -> dict[str, Any]:
    ensure_regulation_schema()
    con = _connect(read_only=True)
    try:
        row = con.execute("""
            SELECT
              (SELECT count(*) FROM regulation_documents WHERE status = 'active') AS documents,
              (SELECT count(*) FROM regulation_articles WHERE status = 'active') AS active_articles,
              (SELECT count(*) FROM regulation_articles) AS all_articles,
              (SELECT count(*) FROM regulation_change_log) AS changes,
              (SELECT max(CAST(updated_at AS VARCHAR)) FROM regulation_articles) AS last_updated,
              (SELECT max(CAST(created_at AS VARCHAR)) FROM regulation_change_log) AS last_change
        """).fetchdf().to_dict("records")[0]
        return {k: (int(v) if k in ("documents", "active_articles", "all_articles", "changes") else (v or "")) for k, v in row.items()}
    finally:
        con.close()


def list_documents(include_retired: bool = True) -> pd.DataFrame:
    ensure_regulation_schema()
    con = _connect(read_only=True)
    try:
        where = "" if include_retired else "WHERE d.status = 'active'"
        df = con.execute(f"""
            SELECT d.doc_id, d.title, d.short_title, d.source_url, d.note, d.status,
                   d.version, CAST(d.updated_at AS VARCHAR) AS updated_at,
                   (SELECT count(*) FROM regulation_articles a
                    WHERE a.doc_id = d.doc_id AND a.status = 'active') AS active_articles
            FROM regulation_documents d
            {where}
            ORDER BY d.sort_order, d.doc_id
        """).fetchdf()
        return df
    finally:
        con.close()


def list_articles(doc_id: str | None = None, search: str = "", include_retired: bool = True) -> pd.DataFrame:
    ensure_regulation_schema()
    con = _connect(read_only=True)
    try:
        conditions = []
        params: list[Any] = []
        if doc_id:
            conditions.append("a.doc_id = ?")
            params.append(doc_id)
        if not include_retired:
            conditions.append("a.status = 'active'")
        if search:
            conditions.append("(a.article_no ILIKE ? OR a.text ILIKE ? OR d.short_title ILIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        return con.execute(f"""
            SELECT a.article_id, a.doc_id, d.short_title, a.article_no, a.article_index,
                   a.text, a.status, a.version, CAST(a.updated_at AS VARCHAR) AS updated_at,
                   a.updated_by
            FROM regulation_articles a
            JOIN regulation_documents d USING (doc_id)
            {where}
            ORDER BY d.sort_order, a.article_index, a.article_id
        """, params).fetchdf()
    finally:
        con.close()


def get_article(article_id: int) -> dict[str, Any] | None:
    con = _connect(read_only=True)
    try:
        df = con.execute("""
            SELECT a.article_id, a.doc_id, d.short_title, d.title, a.article_no, a.article_index,
                   a.text, a.status, a.version, CAST(a.updated_at AS VARCHAR) AS updated_at, a.updated_by
            FROM regulation_articles a JOIN regulation_documents d USING (doc_id)
            WHERE a.article_id = ?
        """, [int(article_id)]).fetchdf()
        rows = _json_records(df)
        return rows[0] if rows else None
    finally:
        con.close()


def recent_changes(limit: int = 30) -> pd.DataFrame:
    ensure_regulation_schema()
    con = _connect(read_only=True)
    try:
        return con.execute("""
            SELECT c.change_id, CAST(c.created_at AS VARCHAR) AS created_at, c.action, c.record_type,
                   c.doc_id, COALESCE(d.short_title, c.doc_id) AS short_title, c.article_id, c.article_no,
                   c.reason, c.operator, c.before_json, c.after_json
            FROM regulation_change_log c
            LEFT JOIN regulation_documents d ON d.doc_id = c.doc_id
            ORDER BY c.change_id DESC LIMIT ?
        """, [int(limit)]).fetchdf()
    finally:
        con.close()


def article_history(article_id: int, limit: int = 8) -> pd.DataFrame:
    con = _connect(read_only=True)
    try:
        return con.execute("""
            SELECT change_id, CAST(created_at AS VARCHAR) AS created_at, action, reason, operator
            FROM regulation_change_log
            WHERE article_id = ?
            ORDER BY change_id DESC LIMIT ?
        """, [int(article_id), int(limit)]).fetchdf()
    finally:
        con.close()


def _article_row(con, article_id: int) -> dict[str, Any]:
    df = con.execute("""
        SELECT a.article_id, a.doc_id, d.short_title, a.article_no, a.article_index, a.text,
               a.status, a.version, CAST(a.updated_at AS VARCHAR) AS updated_at, a.updated_by
        FROM regulation_articles a JOIN regulation_documents d USING (doc_id)
        WHERE a.article_id = ?
    """, [int(article_id)]).fetchdf()
    rows = _json_records(df)
    if not rows:
        raise ValueError(f"法条不存在：article_id={article_id}")
    return rows[0]


def _check_text(value: str, field: str, min_len: int = 1) -> str:
    value = (value or "").strip()
    if len(value) < min_len:
        raise ValueError(f"{field}不能为空")
    return value


def _check_reason(reason: str) -> str:
    return _check_text(reason, "变更说明", min_len=2)


def _check_operator(operator: str) -> str:
    return _check_text(operator or "演示管理员", "操作人", min_len=1)


def _check_article_no(article_no: str) -> str:
    article_no = _check_text(article_no, "条号")
    if not ARTICLE_NO_RE.match(article_no):
        raise ValueError("条号格式应类似“第一条”“第一百五十八条”或“第一条之一”")
    return article_no


def _bump_doc(con, doc_id: str, operator: str, now: str) -> None:
    con.execute(
        "UPDATE regulation_documents SET version = version + 1, updated_at = CAST(? AS TIMESTAMP), updated_by = ? WHERE doc_id = ?",
        [now, operator, doc_id],
    )


def _article_snapshot(con, article_id: int) -> dict[str, Any]:
    return _article_row(con, article_id)


def _insert_log(con, record_type: str, doc_id: str | None, article_id: int | None, article_no: str | None,
                action: str, before_obj: dict | None, after_obj: dict | None, reason: str, operator: str, now: str) -> int:
    next_id = con.execute("SELECT COALESCE(MAX(change_id), 0) + 1 FROM regulation_change_log").fetchone()[0]
    con.execute(
        """INSERT INTO regulation_change_log
           (change_id, record_type, doc_id, article_id, article_no, action, before_json, after_json, reason, operator, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS TIMESTAMP))""",
        [
            int(next_id), record_type, doc_id, article_id, article_no, action,
            json.dumps(before_obj, ensure_ascii=False) if before_obj is not None else None,
            json.dumps(after_obj, ensure_ascii=False) if after_obj is not None else None,
            reason, operator, now,
        ],
    )
    return int(next_id)


def add_document(doc_id: str, title: str, short_title: str, source_url: str, note: str,
                 first_article_no: str, first_article_text: str, reason: str, operator: str = "演示管理员") -> dict[str, Any]:
    ensure_regulation_schema()
    doc_id = (doc_id or "").strip()
    title = _check_text(title, "法规全称", 2)
    short_title = _check_text(short_title, "法规简称", 2)
    source_url = _check_text(source_url, "来源链接", 5)
    if not re.match(r"^https?://", source_url):
        raise ValueError("来源链接需以 http:// 或 https:// 开头")
    article_no = _check_article_no(first_article_no)
    text = _check_text(first_article_text, "法条正文", 4)
    reason = _check_reason(reason)
    operator = _check_operator(operator)
    if not DOC_ID_RE.match(doc_id):
        raise ValueError("法规编码需为 3–50 位小写字母/数字/下划线，且以字母开头（如 xx_gongzuo_guicheng）")
    now = _now()
    con = _connect(read_only=False)
    try:
        if con.execute("SELECT count(*) FROM regulation_documents WHERE doc_id = ?", [doc_id]).fetchone()[0]:
            raise ValueError(f"法规编码已存在：{doc_id}")
        if con.execute("SELECT count(*) FROM regulation_documents WHERE short_title = ?", [short_title]).fetchone()[0]:
            raise ValueError(f"法规简称已存在：{short_title}")
        sort_order = con.execute("SELECT COALESCE(MAX(sort_order), -1) + 1 FROM regulation_documents").fetchone()[0]
        new_aid = con.execute("SELECT COALESCE(MAX(article_id), 0) + 1 FROM regulation_articles").fetchone()[0]
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute(
                """INSERT INTO regulation_documents
                   (doc_id, title, short_title, source_url, note, file, status, version, sort_order, updated_at, updated_by)
                   VALUES (?, ?, ?, ?, ?, '', 'active', 1, ?, CAST(? AS TIMESTAMP), ?)""",
                [doc_id, title, short_title, source_url, note or "", int(sort_order), now, operator],
            )
            con.execute(
                """INSERT INTO regulation_articles
                   (article_id, doc_id, article_no, article_index, text, status, version, updated_at, updated_by)
                   VALUES (?, ?, ?, 1, ?, 'active', 1, CAST(? AS TIMESTAMP), ?)""",
                [int(new_aid), doc_id, article_no, text, now, operator],
            )
            doc_obj = {"doc_id": doc_id, "title": title, "short_title": short_title, "source_url": source_url, "note": note or "", "status": "active", "version": 1}
            art_obj = _article_row(con, int(new_aid))
            _insert_log(con, "document", doc_id, None, None, "新增法规", None, doc_obj, reason, operator, now)
            _insert_log(con, "article", doc_id, int(new_aid), article_no, "新增法条", None, art_obj, reason, operator, now)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()
    rebuild = rebuild_regulation_index()
    log_activity("内容维护", "新增法规", "成功", f"{short_title}（{doc_id}）；{len([rebuild])} 项索引已重建")
    return {"doc_id": doc_id, "article_id": int(new_aid), "articles": rebuild["articles"]}


def add_article(doc_id: str, article_no: str, text: str, reason: str, operator: str = "演示管理员") -> dict[str, Any]:
    ensure_regulation_schema()
    article_no = _check_article_no(article_no)
    text = _check_text(text, "法条正文", 4)
    reason = _check_reason(reason)
    operator = _check_operator(operator)
    now = _now()
    con = _connect(read_only=False)
    try:
        doc = con.execute("SELECT short_title FROM regulation_documents WHERE doc_id = ? AND status = 'active'", [doc_id]).fetchdf()
        if doc.empty:
            raise ValueError(f"未找到可用法规：{doc_id}")
        short_title = doc.iloc[0]["short_title"]
        if con.execute("SELECT count(*) FROM regulation_articles WHERE doc_id = ? AND article_no = ?", [doc_id, article_no]).fetchone()[0]:
            raise ValueError(f"《{short_title}》已存在{article_no}；要修订请使用“修改法条”")
        new_aid = con.execute("SELECT COALESCE(MAX(article_id), 0) + 1 FROM regulation_articles").fetchone()[0]
        max_idx = con.execute("SELECT COALESCE(MAX(article_index), 0) FROM regulation_articles WHERE doc_id = ?", [doc_id]).fetchone()[0]
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute(
                """INSERT INTO regulation_articles
                   (article_id, doc_id, article_no, article_index, text, status, version, updated_at, updated_by)
                   VALUES (?, ?, ?, ?, ?, 'active', 1, CAST(? AS TIMESTAMP), ?)""",
                [int(new_aid), doc_id, article_no, int(max_idx) + 1, text, now, operator],
            )
            _bump_doc(con, doc_id, operator, now)
            art_obj = _article_row(con, int(new_aid))
            _insert_log(con, "article", doc_id, int(new_aid), article_no, "新增法条", None, art_obj, reason, operator, now)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()
    rebuild = rebuild_regulation_index()
    log_activity("内容维护", "新增法条", "成功", f"《{short_title}》{article_no}；当前 {rebuild['articles']} 条")
    return {"doc_id": doc_id, "article_id": int(new_aid), "articles": rebuild["articles"]}


def update_article(article_id: int, article_no: str, text: str, reason: str, operator: str = "演示管理员") -> dict[str, Any]:
    ensure_regulation_schema()
    article_no = _check_article_no(article_no)
    text = _check_text(text, "法条正文", 4)
    reason = _check_reason(reason)
    operator = _check_operator(operator)
    now = _now()
    con = _connect(read_only=False)
    try:
        before = _article_row(con, int(article_id))
        if before["article_no"] == article_no and before["text"] == text:
            raise ValueError("内容没有变化，未保存")
        if before["article_no"] != article_no:
            if con.execute(
                "SELECT count(*) FROM regulation_articles WHERE doc_id = ? AND article_no = ? AND article_id <> ?",
                [before["doc_id"], article_no, int(article_id)],
            ).fetchone()[0]:
                raise ValueError(f"同一法规下已存在{article_no}")
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute(
                "UPDATE regulation_articles SET article_no = ?, text = ?, version = version + 1, updated_at = CAST(? AS TIMESTAMP), updated_by = ? WHERE article_id = ?",
                [article_no, text, now, operator, int(article_id)],
            )
            _bump_doc(con, before["doc_id"], operator, now)
            after = _article_row(con, int(article_id))
            _insert_log(con, "article", before["doc_id"], int(article_id), article_no, "修改法条", before, after, reason, operator, now)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()
    rebuild = rebuild_regulation_index()
    log_activity("内容维护", "修改法条", "成功", f"《{before['short_title']}》{article_no}；当前 {rebuild['articles']} 条")
    return {"article_id": int(article_id), "articles": rebuild["articles"]}


def set_article_status(article_id: int, new_status: str, reason: str, operator: str = "演示管理员") -> dict[str, Any]:
    ensure_regulation_schema()
    if new_status not in ("active", "retired"):
        raise ValueError("状态只能是 active 或 retired")
    reason = _check_reason(reason)
    operator = _check_operator(operator)
    now = _now()
    con = _connect(read_only=False)
    try:
        before = _article_row(con, int(article_id))
        if before["status"] == new_status:
            raise ValueError("当前状态未变化")
        action = "停用法条" if new_status == "retired" else "恢复法条"
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute(
                "UPDATE regulation_articles SET status = ?, version = version + 1, updated_at = CAST(? AS TIMESTAMP), updated_by = ? WHERE article_id = ?",
                [new_status, now, operator, int(article_id)],
            )
            _bump_doc(con, before["doc_id"], operator, now)
            after = _article_row(con, int(article_id))
            _insert_log(con, "article", before["doc_id"], int(article_id), before["article_no"], action, before, after, reason, operator, now)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()
    rebuild = rebuild_regulation_index()
    log_activity("内容维护", action, "成功", f"《{before['short_title']}》{before['article_no']}；当前 {rebuild['articles']} 条")
    return {"article_id": int(article_id), "status": new_status, "articles": rebuild["articles"]}


def rollback_change(change_id: int, operator: str = "演示管理员") -> dict[str, Any]:
    ensure_regulation_schema()
    operator = _check_operator(operator)
    now = _now()
    con = _connect(read_only=False)
    try:
        df = con.execute("""
            SELECT change_id, record_type, article_id, action, before_json
            FROM regulation_change_log WHERE change_id = ?
        """, [int(change_id)]).fetchdf()
        rows = _json_records(df)
        if not rows:
            raise ValueError("变更记录不存在")
        log_row = rows[0]
        if log_row["record_type"] != "article" or not log_row.get("before_json"):
            raise ValueError("该变更没有可回滚的旧版本（新增记录请使用停用/编辑）")
        if log_row["article_id"] is None:
            raise ValueError("该变更没有关联法条")
        before = json.loads(log_row["before_json"])
        current = _article_row(con, int(log_row["article_id"]))
        target_no = before["article_no"]
        if current["article_no"] != target_no:
            if con.execute(
                "SELECT count(*) FROM regulation_articles WHERE doc_id = ? AND article_no = ? AND article_id <> ?",
                [current["doc_id"], target_no, int(log_row["article_id"])],
            ).fetchone()[0]:
                raise ValueError(f"无法回滚：{target_no} 已被其他法条占用")
        if current["text"] == before["text"] and current["article_no"] == target_no and current["status"] == before["status"]:
            raise ValueError("当前内容已与目标版本一致")
        con.execute("BEGIN TRANSACTION")
        try:
            con.execute(
                "UPDATE regulation_articles SET article_no = ?, text = ?, status = ?, version = version + 1, updated_at = CAST(? AS TIMESTAMP), updated_by = ? WHERE article_id = ?",
                [target_no, before["text"], before["status"], now, operator, int(log_row["article_id"])],
            )
            _bump_doc(con, current["doc_id"], operator, now)
            after = _article_row(con, int(log_row["article_id"]))
            _insert_log(con, "article", current["doc_id"], int(log_row["article_id"]), target_no, "回滚法条", current, after,
                        f"回滚至变更 #{int(change_id)}", operator, now)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()
    rebuild = rebuild_regulation_index()
    log_activity("内容维护", "回滚法条", "成功", f"回滚变更 #{int(change_id)}；当前 {rebuild['articles']} 条")
    return {"article_id": int(log_row["article_id"]), "articles": rebuild["articles"]}
