"""P2 语义层：把自然语言问题编译成受约束的 QueryPlan JSON，再由程序生成 DuckDB SQL。

模型只允许选择语义层中声明的 domain / metrics / dimensions / filters；
不信任模型直接写 SQL。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from .llm import LLMClient, LLMUnavailable

ROOT = Path(__file__).resolve().parents[1]
LAYER_PATH = ROOT / "data" / "semantic" / "p2_semantic.yaml"


class PlanError(ValueError):
    pass


TOP_N_RE = re.compile(
    r"(?:(?:最高|最低|最多|最少)(?:的)?\s*[0-9一二三四五六七八九十百零〇两]+\s*个?"
    r"|前\s*[0-9一二三四五六七八九十百零〇两]+"
    r"|top\s*[0-9]+"
    r"|排名)",
    re.IGNORECASE,
)


def asks_top_n(question: str) -> bool:
    return bool(TOP_N_RE.search(question or ""))


def normalize_plan_for_question(plan: dict[str, Any], question: str) -> tuple[dict[str, Any], bool]:
    """编译前的确定性规范化：
    - 已被 filters 等值固定的字段，不再作为维度重复输出；
    - 问题没有明确要求“前N/最高N/排名”时，去掉模型擅自加的 limit；
    - 若排序字段因维度移除而失效，则去掉 sort。
    返回 (新 plan, 是否发生改动)。
    """
    p = json.loads(json.dumps(plan, ensure_ascii=False))
    filters = p.get("filters", {})
    dims = p.get("dimensions", [])
    new_dims = [d for d in dims if d not in filters]
    changed = new_dims != dims
    p["dimensions"] = new_dims
    if p.get("limit") is not None and not asks_top_n(question):
        p.pop("limit", None)
        changed = True
    sort = p.get("sort")
    if sort and sort.get("field") not in set(p.get("metrics", [])) | set(p.get("dimensions", [])):
        p.pop("sort", None)
        changed = True
    return p, changed


def load_layer(path: Path = LAYER_PATH) -> dict[str, Any]:
    layer = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(layer, dict) or "domains" not in layer:
        raise ValueError(f"语义层格式错误：{path}")
    # 新表接入后可在 data/semantic/extensions/ 追加领域定义；基础评测仍可复现。
    ext_dir = ROOT / "data" / "semantic" / "extensions"
    if ext_dir.exists():
        for ext_path in sorted(ext_dir.glob("*.yaml")):
            try:
                ext = yaml.safe_load(ext_path.read_text(encoding="utf-8")) or {}
                for domain_id, domain_def in (ext.get("domains") or {}).items():
                    layer["domains"][domain_id] = domain_def
            except Exception:
                continue
    return layer


def layer_summary(layer: dict[str, Any]) -> str:
    lines: list[str] = []
    for domain_id, domain in layer["domains"].items():
        lines.append(f"domain={domain_id}（{domain.get('label', '')}；{domain.get('description', '')}）")
        metric_parts = []
        for mid, m in domain.get("metrics", {}).items():
            metric_parts.append(f"{mid}（{m.get('label', '')}）")
        lines.append("  metrics：" + "；".join(metric_parts))
        dim_parts = []
        for did, d in domain.get("dimensions", {}).items():
            dim_parts.append(f"{did}（{d.get('label', '')}）")
        lines.append("  dimensions：" + "；".join(dim_parts))
        filter_parts = []
        for fid, f in domain.get("filters", {}).items():
            filter_parts.append(f"{fid}（{f.get('label', '')}）")
        lines.append("  filters：" + "；".join(filter_parts))
    return "\n".join(lines)


def canonical_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """统一 key 顺序，便于 prompt 示例与对比；保留空字段。"""
    out: dict[str, Any] = {
        "domain": plan.get("domain"),
        "metrics": plan.get("metrics", []),
        "dimensions": plan.get("dimensions", []),
        "filters": plan.get("filters", {}),
    }
    if plan.get("sort"):
        out["sort"] = plan["sort"]
    if plan.get("limit") is not None:
        out["limit"] = plan["limit"]
    return out


FEWSHOT_EXAMPLES: list[tuple[str, dict[str, Any]]] = [
    (
        "按村统计补贴发放的金额",
        {"domain": "benefit", "metrics": ["benefit_total_amount"], "dimensions": ["village"], "filters": {}},
    ),
    (
        "每个补贴项目有多少笔发放记录",
        {"domain": "benefit", "metrics": ["payment_count"], "dimensions": ["project"], "filters": {}},
    ),
    (
        "死亡人员中，仍在领取补贴的有多少人",
        {"domain": "benefit", "metrics": ["deceased_person_count"], "dimensions": [], "filters": {}},
    ),
    (
        "2026年6月各村发放了多少补贴",
        {"domain": "benefit", "metrics": ["benefit_total_amount"], "dimensions": ["village"], "filters": {"month": "2026-06"}},
    ),
    (
        "农村低保金一共发了多少笔补贴",
        {"domain": "benefit", "metrics": ["payment_count"], "dimensions": [], "filters": {"project": "农村低保金"}},
    ),
    (
        "按省份统计政府采购的项目数量和预算总额",
        {"domain": "procurement", "metrics": ["project_count", "budget_total_wan"], "dimensions": ["province"], "filters": {}},
    ),
    (
        "项目数量最多的5个省份",
        {"domain": "procurement", "metrics": ["project_count"], "dimensions": ["province"], "filters": {}, "sort": {"field": "project_count", "direction": "desc"}, "limit": 5},
    ),
    (
        "广东省政府采购项目数量",
        {"domain": "procurement", "metrics": ["project_count"], "dimensions": [], "filters": {"province": "广东"}},
    ),
    (
        "体育行业的政府采购预算总额",
        {"domain": "procurement", "metrics": ["budget_total_wan"], "dimensions": [], "filters": {"industry": "体育"}},
    ),
]

VEHICLE_EXAMPLES: list[tuple[str, dict[str, Any]]] = [
    (
        "各车辆的行驶里程合计",
        {"domain": "vehicle", "metrics": ["mileage_total_km"], "dimensions": ["vehicle_id"], "filters": {}},
    ),
    (
        "周末用车次数最多的3辆车",
        {"domain": "vehicle", "metrics": ["weekend_trip_count"], "dimensions": ["vehicle_id"], "filters": {}, "sort": {"field": "weekend_trip_count", "direction": "desc"}, "limit": 3},
    ),
    (
        "各用途的用车次数",
        {"domain": "vehicle", "metrics": ["trip_count"], "dimensions": ["purpose"], "filters": {}},
    ),
]


PLAN_RULES = """
规则（必须遵守）：
1. 只输出一个 JSON 对象，不要解释、不要 Markdown 代码围栏。
2. domain 必须来自“可用语义层”中已声明的 domain；metrics 至少选 1 个；dimensions 可以为空数组。
3. metrics / dimensions / filters 的 key 只能使用语义层中该 domain 下声明的 ID，禁止自造字段或 SQL。
4. 问“各村 / 各补贴项目 / 各月”时，分别设置 dimensions 为 village / project / month；问“各省 / 各阶段 / 各行业 / 各类型”时，设置 province / phase / industry / it_type。以上为常见领域示例；新增领域按其语义层中已声明的 ID 使用。
5. “死亡后仍领取”使用 deceased_payment_count、deceased_amount 或 deceased_person_count；“笔数/人次”用 payment_count；“人数”用 person_count；“平均”用 avg_amount / avg_budget_wan。
6. 问“合计/总数/是多少”时通常不加 dimensions；问“最高/排名/前N”时才给 sort 和 limit（limit 只能是 1–200 的整数）。
7. 普通问题不要自动加 limit（尤其不要默认 limit=10）；只有问题明确要求“前N/最高N/最低N/排名”时才写 limit 和 sort。
8. filters 的值是字符串；时间按 YYYY-MM 格式（如 2026-03）。没有筛选条件就用空对象 {}。
9. 输出字段只能是：domain, metrics, dimensions, filters, sort, limit。
10. 不确定时选择最接近的已声明指标，不要输出 SQL 或计算表达式。
11. 如果 filters 已经给出某字段的具体值（如 village=青山村、industry=文化），不要再把同一字段放进 dimensions；只有当问题还明确要求按其他字段分组时才保留 dimensions。
12. “各 X 的最高/最低/平均……”是在每个 X 分组下的聚合值，不要因为出现“最高”就加 limit/sort；“最高的 N 个 X / 前 N”才是排名，才加 sort + limit。
13. 若问题明显不属于任何已声明领域（例如法规条文、天气、股票等），不要强行套用无关指标；请输出 {"domain": null, "metrics": [], "dimensions": [], "filters": {}}。
"""


def build_plan_messages(question: str, layer: dict[str, Any]) -> list[dict[str, str]]:
    vehicle_hints = ("车辆", "公车", "用车", "里程", "车牌", "驾驶员")
    vehicle_related = "vehicle" in layer.get("domains", {}) and any(h in (question or "") for h in vehicle_hints)
    if vehicle_related:
        examples_to_use = FEWSHOT_EXAMPLES + VEHICLE_EXAMPLES
        prompt_layer = layer
    else:
        # 未涉及公务用车的问题，不把扩展领域混入基础提示词，保证基础评测与性能稳定。
        prompt_layer = {
            **layer,
            "domains": {k: v for k, v in layer.get("domains", {}).items() if k != "vehicle"},
        }
        examples_to_use = FEWSHOT_EXAMPLES
    # Extension domains (added via 数据接入 → 语义配置) get small auto examples so the
    # planner can see their metric/dimension IDs in a concrete QueryPlan shape.
    _base_ids = {"benefit", "procurement", "vehicle"}
    for _did, _dom in (prompt_layer.get("domains") or {}).items():
        if _did in _base_ids or not isinstance(_dom, dict):
            continue
        _metrics = _dom.get("metrics") or {}
        _dims = _dom.get("dimensions") or {}
        if not _metrics:
            continue
        _mid = next(iter(_metrics))
        _mlabel = str(_metrics[_mid].get("label") or _mid)
        if _dims:
            _did_dim = next(iter(_dims))
            _dlabel = str(_dims[_did_dim].get("label") or _did_dim)
            examples_to_use = list(examples_to_use) + [
                (f"各{_dlabel}的{_mlabel}", {"domain": _did, "metrics": [_mid], "dimensions": [_did_dim], "filters": {}}),
            ]
        else:
            examples_to_use = list(examples_to_use) + [
                (f"{_mlabel}是多少", {"domain": _did, "metrics": [_mid], "dimensions": [], "filters": {}}),
            ]
    examples = "\n\n".join(
        f"问题：{q}\nJSON：{json.dumps(canonical_plan(p), ensure_ascii=False)}"
        for q, p in examples_to_use
    )
    system = (
        "你是严谨的语义查询规划器。你的任务是把中文问题转换成受约束的 QueryPlan JSON。"
        "你只能选择给定的指标、维度和筛选字段；不要写 SQL；不要解释。"
    )
    user = (
        f"可用语义层：\n{layer_summary(prompt_layer)}\n\n"
        f"输出 JSON 结构：\n"
        '{"domain": "...", "metrics": ["..."], "dimensions": ["..."], "filters": {}}'
        '（只有排名/前N题才额外加 sort 和 limit）\n'
        f"{PLAN_RULES}\n参考示例：\n{examples}\n\n"
        f"新问题：{question}\n只输出 JSON："
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def parse_plan(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise PlanError("模型未返回 JSON 对象。")
    try:
        plan = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise PlanError(f"JSON 解析失败：{exc}") from exc
    if not isinstance(plan, dict):
        raise PlanError("QueryPlan 必须是 JSON 对象。")
    return plan


def validate_plan(plan: dict[str, Any], layer: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(plan, dict):
        raise PlanError("QueryPlan 必须是 JSON 对象。")
    domain_id = plan.get("domain")
    if domain_id not in layer["domains"]:
        raise PlanError(f"不支持的 domain：{domain_id!r}。")
    domain = layer["domains"][domain_id]
    valid_metrics = set(domain.get("metrics", {}))
    valid_dims = set(domain.get("dimensions", {}))
    valid_filters = set(domain.get("filters", {}))

    metrics = plan.get("metrics")
    if isinstance(metrics, str):
        metrics = [metrics]
    if not isinstance(metrics, list) or not metrics:
        raise PlanError("metrics 必须是非空数组。")
    if any(m not in valid_metrics for m in metrics):
        bad = [m for m in metrics if m not in valid_metrics]
        raise PlanError(f"未声明的 metrics：{bad}。可用：{sorted(valid_metrics)}")
    if len(set(metrics)) != len(metrics):
        raise PlanError("metrics 不能重复。")

    dims = plan.get("dimensions", [])
    if isinstance(dims, str):
        dims = [dims]
    if dims is None:
        dims = []
    if not isinstance(dims, list):
        raise PlanError("dimensions 必须是数组。")
    if any(d not in valid_dims for d in dims):
        bad = [d for d in dims if d not in valid_dims]
        raise PlanError(f"未声明的 dimensions：{bad}。可用：{sorted(valid_dims)}")
    if len(set(dims)) != len(dims):
        raise PlanError("dimensions 不能重复。")

    filters = plan.get("filters", {})
    if filters is None:
        filters = {}
    if not isinstance(filters, dict):
        raise PlanError("filters 必须是对象。")
    if any(k not in valid_filters for k in filters):
        bad = [k for k in filters if k not in valid_filters]
        raise PlanError(f"未声明的 filters：{bad}。可用：{sorted(valid_filters)}")
    for k, v in filters.items():
        if v is None or isinstance(v, (dict, list)):
            raise PlanError(f"filters.{k} 必须是标量字符串或数字。")
        filters[k] = str(v)

    sort = plan.get("sort")
    if sort is not None:
        if not isinstance(sort, dict) or "field" not in sort:
            raise PlanError("sort 必须是 {field, direction} 对象。")
        field = sort.get("field")
        if field not in set(metrics) | set(dims):
            raise PlanError(f"sort.field 必须来自已选 metrics/dimensions：{field!r}")
        direction = str(sort.get("direction", "desc")).lower()
        if direction not in {"asc", "desc"}:
            raise PlanError("sort.direction 只能是 asc 或 desc。")
        sort = {"field": field, "direction": direction}

    limit = plan.get("limit")
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise PlanError("limit 必须是整数。")
        if not 1 <= limit <= 200:
            raise PlanError("limit 必须在 1–200 之间。")
        if sort is None:
            raise PlanError("给 limit 时必须同时给 sort（例如 sort.field=metrics[0]）。")

    return canonical_plan({
        "domain": domain_id,
        "metrics": metrics,
        "dimensions": dims,
        "filters": filters,
        "sort": sort,
        "limit": limit,
    })


def _quote_literal(value: Any) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def compile_plan(plan: dict[str, Any], layer: dict[str, Any]) -> str:
    plan = validate_plan(plan, layer)
    domain = layer["domains"][plan["domain"]]
    metrics = domain["metrics"]
    dims = domain["dimensions"]
    filters = domain["filters"]
    table = domain["table"]

    select_parts: list[str] = []
    group_exprs: list[str] = []
    aliases: dict[str, str] = {}
    for did in plan["dimensions"]:
        d = dims[did]
        label = d["label"]
        select_parts.append(f'{d["expr"]} AS "{label}"')
        group_exprs.append(d["expr"])
        aliases[did] = label
    for mid in plan["metrics"]:
        m = metrics[mid]
        label = m["label"]
        select_parts.append(f'{m["expr"]} AS "{label}"')
        aliases[mid] = label

    where_parts: list[str] = []
    for fid, value in plan.get("filters", {}).items():
        f = filters[fid]
        where_parts.append(f'{f["expr"]} = {_quote_literal(value)}')

    sql = "SELECT\n  " + ",\n  ".join(select_parts) + f"\nFROM {table}"
    if where_parts:
        sql += "\nWHERE " + " AND ".join(where_parts)
    if group_exprs:
        sql += "\nGROUP BY " + ", ".join(group_exprs)
    sort = plan.get("sort")
    if sort:
        sql += f'\nORDER BY "{aliases[sort["field"]]}" {sort["direction"].upper()}'
    elif plan["dimensions"]:
        # 无显式排序时给一个确定性顺序；结果比较不依赖行序。
        sql += "\nORDER BY 1 ASC"
    if plan.get("limit") is not None:
        sql += f'\nLIMIT {int(plan["limit"])}'
    return sql


def query_semantic(
    question: str,
    llm: LLMClient,
    layer: dict[str, Any] | None = None,
    max_retries: int = 2,
) -> dict[str, Any]:
    """让模型输出 QueryPlan，程序编译并执行；失败时把错误反馈给模型重试。"""
    from .text2sql import execute_sql  # 延迟导入，避免模块循环

    layer = layer or load_layer()
    messages = build_plan_messages(question, layer)
    result: dict[str, Any] = {
        "question": question,
        "plan": None,
        "sql": None,
        "df": None,
        "raw": None,
        "attempts": 0,
        "error": None,
        "method": "semantic_llm",
    }
    last_error = ""
    for attempt in range(1, max_retries + 2):
        result["attempts"] = attempt
        try:
            raw = llm.chat(messages, temperature=0.0, max_tokens=350, timeout=180, format="json")
            result["raw"] = raw
            plan = parse_plan(raw)
            plan = validate_plan(plan, layer)
            raw_plan = json.loads(json.dumps(plan, ensure_ascii=False))
            plan, changed = normalize_plan_for_question(plan, question)
            sql = compile_plan(plan, layer)
            df = execute_sql(sql)
            result.update({"plan": plan, "raw_plan": raw_plan, "normalized": changed, "sql": sql, "df": df, "error": None})
            return result
        except (LLMUnavailable, PlanError, Exception) as exc:
            last_error = str(exc)
            if isinstance(exc, LLMUnavailable):
                result["error"] = last_error
                return result
            messages = messages + [
                {"role": "assistant", "content": result["raw"] or ""},
                {"role": "user", "content": f"上一次输出未通过校验：{last_error}\n请严格按规则修正，只输出 JSON。"},
            ]
    result["error"] = last_error or "语义层生成失败。"
    return result
