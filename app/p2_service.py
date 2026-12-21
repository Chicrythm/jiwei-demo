"""数据问答服务：指标口径查询（首选）→ 常用问题 → 全库实时 SQL（实验）的统一入口。"""
from __future__ import annotations

from typing import Any

from .llm import LLMClient
from .semantic import load_layer, query_semantic
from .text2sql import EXAMPLES, _source_note, ask as ask_sql, execute_sql, match_example

CURATED_ONLY_EXAMPLES = {
    "预算金额最高的5个政府采购项目",
    "哪些人去世后仍在领取补贴",
    "同一银行账号被多个不同人员使用的账号",
    "同一人同一项目同一天同一金额重复领取的记录",
    "最近新增的法规条文",
    "最近修改的法规条文",
}
ROW_LEVEL_HINTS = ("哪些人", "列出", "名单", "明细", "记录", "账号", "项目名称", "合同名称")
LEGAL_TOPIC_HINTS = ("法规", "法条", "条文", "条例", "法律")
STRUCTURED_TOPIC_HINTS = ("补贴", "采购", "招标", "中标", "预算", "车辆", "公车", "用车", "里程", "车牌", "驾驶员", "低保", "耕地", "发放", "领取")


def is_row_level_question(question: str) -> bool:
    return any(hint in (question or "") for hint in ROW_LEVEL_HINTS)


def is_pure_regulation_question(question: str) -> bool:
    """法规内容问题不应被补贴/采购/公车语义层“编”成无关统计。"""
    q = question or ""
    return any(h in q for h in LEGAL_TOPIC_HINTS) and not any(h in q for h in STRUCTURED_TOPIC_HINTS)

def recommended_engine(llm: LLMClient) -> str:
    """默认使用指标口径查询；轻量 0.5B 场景优先使用常用问题。"""
    model = (llm.model or "").lower()
    if llm.provider == "offline":
        return "curated"
    if "0.5b" in model:
        return "curated"
    return "auto"


def ask_p2(question: str, llm: LLMClient | None, engine: str = "auto", max_retries: int = 2) -> dict[str, Any]:
    question = (question or "").strip()
    result: dict[str, Any] = {
        "question": question,
        "sql": None,
        "df": None,
        "method": None,
        "plan": None,
        "warning": None,
        "warning_detail": None,
        "source_note": None,
        "error": None,
        "error_detail": None,
        "attempts": None,
    }
    if not question:
        result["error"] = "请输入问题后再查询。"
        return result

    ex = match_example(question)
    row_level = is_row_level_question(question) or (ex is not None and ex["question"] in CURATED_ONLY_EXAMPLES)

    # 语义层只支持聚合；明细/记录类问题优先使用已校验示例，避免把“哪些人”答成“有多少人”。
    if row_level and ex is not None:
        try:
            df = execute_sql(ex["sql"])
            result.update({
                "sql": ex["sql"],
                "df": df,
                "method": "curated_example",
                "source_note": _source_note(ex["sql"]),
            })
            return result
        except Exception as exc:
            result["error"] = "预置查询暂时无法执行，请稍后重试或联系管理员。"
            result["error_detail"] = str(exc)
            return result
    if row_level and engine == "semantic":
        result["error"] = (
            "这个问题需要明细或记录级查询，当前常用问题中没有匹配项。"
            "请换一种问法，或选择“全库实时 SQL（实验）”。"
        )
        return result

    # 领域守卫：法规内容不走指标口径，避免被强行映射成补贴/采购统计；
    # 但“智能问答”允许直接回退到全库实时 SQL（当前实时读取 regulation_* 等全部表）。
    skip_semantic = False
    semantic_error = None
    if row_level and engine == "auto":
        skip_semantic = True
        semantic_error = "该问题属于明细/记录级查询，未使用指标口径查询。"
    if ex is None and is_pure_regulation_question(question):
        if engine == "semantic":
            result["error"] = (
                "这个问题属于法规内容，不能按补贴、采购或公务用车指标统计。"
                "请在“法规检索”中查询法规全文；如需查“最近新增/修改的法规条文”，请使用“常用问题”。"
                "如需自由探索，可选择“全库实时 SQL（实验）”。"
            )
            return result
        if engine == "auto":
            skip_semantic = True
            semantic_error = "该问题涉及法规内容或跨表查询，未使用指标口径查询。"

    if not skip_semantic and engine in ("auto", "semantic") and llm and llm.provider != "offline":
        sem = query_semantic(question, llm, load_layer(), max_retries=max_retries)
        if sem.get("error") is None and sem.get("df") is not None:
            sql = sem["sql"]
            result.update({
                "sql": sql,
                "df": sem["df"],
                "method": "semantic_llm",
                "plan": sem.get("plan"),
                "attempts": sem.get("attempts"),
                "source_note": _source_note(sql),
            })
            return result
        semantic_error = sem.get("error") or "未能按指标口径理解该问题。"
        if engine == "semantic":
            result["error"] = "未能按指标口径完成查询。可以换一种问法，或改用“常用问题”。"
            result["error_detail"] = semantic_error
            result["attempts"] = sem.get("attempts")
            return result

    if engine in ("auto", "curated"):
        if ex:
            try:
                df = execute_sql(ex["sql"])
                result.update({
                    "sql": ex["sql"],
                    "df": df,
                    "method": "curated_example",
                    "source_note": _source_note(ex["sql"]),
                    "warning": (
                        "按指标口径未得到可用结果，已使用常用问题返回。"
                        if semantic_error
                        else None
                    ),
                    "warning_detail": semantic_error if semantic_error else None,
                })
                return result
            except Exception as exc:
                semantic_error = (semantic_error or "") + f" 示例 SQL 失败：{exc}"

    if engine in ("auto", "free") and llm and llm.provider != "offline":
        free = ask_sql(question, llm=llm, prefer_llm=True)
        if free.get("df") is not None:
            method = "curated_example" if free.get("method") == "curated_example" else "free_sql_llm"
            warning = "已使用全库实时 SQL 返回结果，请核对数据来源与口径。" if method == "free_sql_llm" else None
            result.update({
                "sql": free.get("sql"),
                "df": free.get("df"),
                "method": method,
                "source_note": free.get("source_note"),
                "warning": warning,
                "warning_detail": semantic_error or free.get("warning"),
            })
            return result
        semantic_error = (semantic_error or "") + " " + (free.get("error") or "")

    if engine == "curated":
        result["error"] = "常用问题中没有匹配项。请尝试其他问法，或选择“智能问答”。"
    elif engine == "free" and (llm is None or llm.provider == "offline"):
        result["error"] = "当前为离线模式，无法进行全库实时 SQL 查询。请切换模型服务，或选择“常用问题”。"
    else:
        result["error"] = "这次未能完成查询。请换一种问法、尝试常用问题，或稍后重试。"
        result["error_detail"] = semantic_error
    return result
