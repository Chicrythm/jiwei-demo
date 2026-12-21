"""P2 服务：语义层 QueryPlan（首选）→ 校验示例库 → 自由 SQL（实验）的统一入口。"""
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
    """3B/API 模型默认走语义层；只有 0.5B 的极轻场景默认示例库。"""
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
        "source_note": None,
        "error": None,
        "attempts": None,
    }
    if not question:
        result["error"] = "请输入问题。"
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
                "warning": "该问题属于明细/记录类查询，使用已校验示例 SQL（语义层只支持聚合问数）。",
            })
            return result
        except Exception as exc:
            result["warning"] = f"示例 SQL 执行失败：{exc}。"
    if row_level and engine in ("auto", "semantic"):
        result["error"] = (
            "语义层只支持聚合/分组问数；该问题需要明细或记录级查询，"
            "当前示例库未收录。请改用“自由 SQL（实验）”或换一个聚合问法。"
        )
        return result

    # 领域守卫：法规内容不属于补贴/采购/公车语义领域，避免模型把问题强行映射成无关统计。
    if ex is None and engine != "free" and is_pure_regulation_question(question):
        result["error"] = (
            "“语义问数”只对已登记的聚合领域生成 QueryPlan（惠民补贴、公开采购、公务用车）；"
            "法规条文属于法规内容/明细查询，不能强行套用这些语义指标。请使用“法规检索”或“内容维护”。"
            "已收录的受控问法：“最近新增的法规条文”“最近修改的法规条文”；"
            "如需探索其他问法，请切换“自由 SQL（实验）”。"
        )
        return result

    semantic_error = None
    if engine in ("auto", "semantic") and llm and llm.provider != "offline":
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
                "warning": "语义层模式：模型只生成 QueryPlan，SQL 由程序编译并校验；仍需人工核对口径与结果。",
            })
            return result
        semantic_error = sem.get("error") or "语义层未生成可执行计划。"
        if engine == "semantic":
            result["error"] = f"语义层失败：{semantic_error}"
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
                        f"语义层失败：{semantic_error}；已回退到已校验示例库。"
                        if semantic_error
                        else "使用已校验示例库 SQL（未调用大模型规划）。"
                    ),
                })
                return result
            except Exception as exc:
                semantic_error = (semantic_error or "") + f" 示例 SQL 失败：{exc}"

    if engine in ("auto", "free") and llm and llm.provider != "offline":
        free = ask_sql(question, llm=llm, prefer_llm=True)
        if free.get("df") is not None:
            method = "curated_example" if free.get("method") == "curated_example" else "free_sql_llm"
            result.update({
                "sql": free.get("sql"),
                "df": free.get("df"),
                "method": method,
                "source_note": free.get("source_note"),
                "warning": (
                    ("语义层失败：" + semantic_error + "；" if semantic_error else "")
                    + (free.get("warning") or "自由 SQL 由模型生成，需人工核对。")
                ),
            })
            return result
        semantic_error = (semantic_error or "") + " " + (free.get("error") or "")

    if engine == "curated":
        result["error"] = "示例库未收录该问题。"
    else:
        result["error"] = (
            ("语义层失败：" + semantic_error + "。" if semantic_error else "")
            + "未能生成可执行查询。建议切换模型模式、使用示例问题或检查数据层。"
        )
    return result
