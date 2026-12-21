"""P3 结构化文书生成：事实 id 绑定 + 引用 id 绑定 + 程序校验/回修 + 模板兜底。

模型只生成两段 JSON（初步核实叙述、处理建议），其余章节由程序从线索字段直接组装。
"""
from __future__ import annotations

import json
import re
from typing import Any

from .docgen import _deterministic_report, check_report
from .llm import LLMClient, LLMUnavailable
from .rag import RegulationIndex, build_context

FACT_SPECS: list[tuple[str, str, str]] = [
    ("F1", "title", "报告标题"),
    ("F2", "subject", "反映对象"),
    ("F3", "position", "单位职务"),
    ("F4", "source", "线索来源"),
    ("F5", "received_date", "收到日期"),
    ("F6", "allegation", "反映问题"),
    ("F7", "verification", "核实过程"),
    ("F8", "findings", "初步核实发现"),
    ("F9", "evidence", "主要证据"),
]

FORBIDDEN_RE = re.compile(r"构成违纪|已构成|应当给予.{0,10}处分|开除党籍|撤职|移送司法机关")
DATE_RE = re.compile(r"\d{4}\s*年\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?")
AMOUNT_RE = re.compile(r"\d+(?:\.\d+)?\s*元")
COUNT_RE = re.compile(r"\d+\s*(?:笔|人|份|户)")

SYSTEM_PROMPT = """你是纪检监察文书辅助起草助手。你只能依据给定的事实和法规片段起草“初步核实情况报告”的两个字段，并输出 JSON。
必须遵守：
1. 只使用给定事实；不得编造时间、金额、人数、身份、证据；缺失信息写“待核实”。
2. 不写“已构成违纪”“应当给予处分”等定性量纪结论；只使用“反映”“初步核实发现”“待进一步核实”等表述。
3. 不直接写 [编号]；引用的法规编号放在 cite_ids 中，且只能使用给定片段的编号。
4. 你输出的事实 id 必须覆盖叙述中使用的每个具体事实。
5. 只输出一个 JSON 对象，不要解释、不要 Markdown。"""

JSON_SHAPE = """{
  "verification_narrative": {
    "text": "一段话概括核实过程与初步发现，150–350字",
    "fact_ids": ["F7", "F8"],
    "cite_ids": [1]
  },
  "handling_suggestion": {
    "text": "程序性处理建议，40–160字，不作定性量纪",
    "fact_ids": ["F8"],
    "cite_ids": []
  }
}"""


def facts_block(case: dict[str, Any]) -> str:
    return "\n".join(f'{fid}（{label}）：{case.get(key, "待核实")}' for fid, key, label in FACT_SPECS)


def build_messages(case: dict[str, Any], hits) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"给定事实（只能使用这些）：\n{facts_block(case)}\n\n"
                f"可用的法规片段（只能引用这些编号）：\n{build_context(hits)}\n\n"
                f"请输出 JSON，结构如下（不要输出任何解释）：\n{JSON_SHAPE}\n\n"
                "要求：verification_narrative.text 用给定事实概括核实过程和初步发现；"
                "handling_suggestion.text 只能提出继续核实、按程序办理等程序性建议。"
            ),
        },
    ]


def _extract_numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", text or "")


def _canonicalize_dates(text: str) -> str:
    """把 2026年4月8日 / 2026-04-08 统一成 YYYY-MM-DD，避免格式差异误报。"""
    def repl(match: re.Match) -> str:
        y, m, d = match.groups()
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    text = re.sub(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", repl, text or "")
    text = re.sub(r"(\d{4})-(\d{1,2})-(\d{1,2})", lambda m: f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", text)
    return text


def _has_bad_terms(text: str) -> bool:
    return bool(FORBIDDEN_RE.search(text or ""))


def _bigram_repetition(text: str) -> float:
    clean = re.sub(r"\s+", "", text or "")
    if len(clean) < 8:
        return 0.0
    grams = [clean[i:i + 4] for i in range(len(clean) - 3)]
    if not grams:
        return 0.0
    return round(1 - len(set(grams)) / len(grams), 3)


def validate_narrative(obj: dict[str, Any], case: dict[str, Any], hits) -> list[str]:
    """返回校验错误列表；空列表表示通过。"""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["输出不是 JSON 对象。"]
    fact_map = {fid: str(case.get(key, "")) for fid, key, _label in FACT_SPECS}
    valid_facts = set(fact_map)
    valid_cites = set(range(1, len(hits) + 1))

    for section in ("verification_narrative", "handling_suggestion"):
        sec = obj.get(section)
        if not isinstance(sec, dict):
            errors.append(f"缺少 {section} 或格式不是对象。")
            continue
        text = sec.get("text")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{section}.text 不能为空。")
            continue
        fact_ids = sec.get("fact_ids", [])
        cite_ids = sec.get("cite_ids", [])
        if not isinstance(fact_ids, list) or not isinstance(cite_ids, list):
            errors.append(f"{section}.fact_ids / cite_ids 必须是数组。")
            continue
        if not all(isinstance(x, str) and x in valid_facts for x in fact_ids):
            errors.append(f"{section}.fact_ids 含未声明或不存在的事实 id。")
        if not all(isinstance(x, int) and x in valid_cites for x in cite_ids):
            errors.append(f"{section}.cite_ids 含不存在的法规片段编号。")
        if _has_bad_terms(text):
            errors.append(f"{section}.text 出现定性量纪表述。")
        if re.search(r"\[\d+\]", text):
            errors.append(f"{section}.text 不能直接写 [编号]，请使用 cite_ids。")
        if _bigram_repetition(text) > 0.35:
            errors.append(f"{section}.text 重复片段过多。")
        # 数字必须能回链到所声明的事实或所引用的条文（或事实原文中的数字）
        allowed_text = "\n".join(fact_map[fid] for fid in fact_ids if fid in fact_map)
        allowed_text += "\n" + "\n".join(h.text for h in hits if h.index in set(cite_ids))
        allowed_compact = _canonicalize_dates(allowed_text).replace(" ", "")
        for token in _extract_numbers(text):
            if token not in allowed_text:
                errors.append(f"{section}.text 中的数字 {token} 无法回链到所声明的事实/引用。")
                break
        # 日期/金额/计数要能回链到原始事实或引用（宽松地检查整个 case 的事实文本）
        for pattern, label in [(DATE_RE, "日期"), (AMOUNT_RE, "金额"), (COUNT_RE, "计数")]:
            for m in pattern.findall(text):
                candidate = _canonicalize_dates(m).replace(" ", "")
                fallback = _canonicalize_dates("".join(fact_map.values())).replace(" ", "")
                if candidate not in allowed_compact and candidate not in fallback:
                    errors.append(f"{section}.text 中的{label}表述“{m}”无法回链到所声明事实。")
                    break

    v = obj.get("verification_narrative", {}) if isinstance(obj, dict) else {}
    if isinstance(v, dict):
        text = v.get("text", "")
        if isinstance(text, str) and not 40 <= len(text) <= 500:
            errors.append("verification_narrative.text 长度应在 40–500 字之间。")
    h = obj.get("handling_suggestion", {}) if isinstance(obj, dict) else {}
    if isinstance(h, dict):
        text = h.get("text", "")
        if isinstance(text, str) and not 15 <= len(text) <= 220:
            errors.append("handling_suggestion.text 长度应在 15–220 字之间。")
    return errors


def parse_json_output(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("模型未返回 JSON 对象。")
    try:
        obj = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON 解析失败：{exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("输出必须是 JSON 对象。")
    return obj


def assemble_report(case: dict[str, Any], hits, obj: dict[str, Any]) -> str:
    def cite(ids):
        return "".join(f"[{i}]" for i in ids)

    title = case.get("title") or "关于反映有关问题的初步核实情况报告"
    v = obj["verification_narrative"]
    h = obj["handling_suggestion"]
    lines = [
        f"# {title}",
        "> 演示草稿（合成案例）：由结构化模型辅助生成，已经过程序校验，仍需人工核对事实、证据与条款。",
        "",
        "## 一、线索来源",
        f"{case.get('source', '待核实')}，于 {case.get('received_date', '待核实')} 收到。反映对象：{case.get('subject', '待核实')}，{case.get('position', '待核实')}。",
        "",
        "## 二、初步核实情况",
        f"- **反映问题**：{case.get('allegation', '待核实')}",
        f"- **核实过程与初步发现**：{v['text']} {cite(v.get('cite_ids', []))}",
        "",
        "## 三、主要证据",
        case.get("evidence", "待核实"),
        "",
        "## 四、相关法规检索（供审核参考）",
    ]
    if hits:
        for hh in hits:
            snippet = re.sub(r"\s+", " ", hh.text).strip()
            if len(snippet) > 220:
                snippet = snippet[:220] + "……"
            lines.append(f"- [{hh.index}]《{hh.short_title}》{hh.article_no}：{snippet}")
    else:
        lines.append("- 未检索到相关条文，请人工核对。")
    lines += [
        "",
        "## 五、处理建议",
        f"{h['text']} {cite(h.get('cite_ids', []))}",
        "",
        "## 六、说明",
        case.get("notes", "本报告为合成案例演示草稿，不代表真实事实或定性结论。"),
    ]
    return "\n".join(lines)


def generate_structured_report(
    case: dict[str, Any],
    index: RegulationIndex,
    llm: LLMClient | None,
    k: int = 5,
    max_retries: int = 2,
) -> dict[str, Any]:
    query = " ".join(str(case.get(key, "")) for key in ["allegation", "verification", "findings", "title"])
    hits = index.search(query, k=k)
    result: dict[str, Any] = {
        "report": None,
        "hits": hits,
        "used_llm": False,
        "warning": None,
        "checks": None,
        "structured": None,
        "attempts": 0,
    }
    if not llm or llm.provider == "offline" or llm.model.lower().find("0.5b") >= 0:
        result["report"] = _deterministic_report(case, hits)
        result["warning"] = "未使用大模型结构化生成（离线模式或当前为 0.5B 模型），已用规则模板。"
        result["checks"] = check_report(result["report"], hits)
        return result
    if not hits:
        result["report"] = _deterministic_report(case, hits)
        result["warning"] = "未检索到法规片段，已用规则模板。"
        result["checks"] = check_report(result["report"], hits)
        return result

    messages = build_messages(case, hits)
    last_errors: list[str] = []
    for attempt in range(1, max_retries + 2):
        result["attempts"] = attempt
        try:
            raw = llm.chat(messages, temperature=0.2, max_tokens=900, timeout=180, format="json")
            obj = parse_json_output(raw)
            errors = validate_narrative(obj, case, hits)
            if errors:
                last_errors = errors
                messages = messages + [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": "上一次输出未通过校验：" + "；".join(errors[:5]) + "。请修正后只输出 JSON。"},
                ]
                continue
            result["structured"] = obj
            result["report"] = assemble_report(case, hits, obj)
            result["used_llm"] = True
            result["warning"] = "结构化生成：事实 id / 引用 id 由程序校验，仍需人工核对。"
            result["checks"] = check_report(result["report"], hits)
            return result
        except (LLMUnavailable, ValueError, Exception) as exc:
            last_errors = [str(exc)]
            messages = messages + [
                {"role": "assistant", "content": ""},
                {"role": "user", "content": f"上一次输出无法解析或调用失败：{exc}。请严格按 JSON 结构重新输出。"},
            ]
    result["report"] = _deterministic_report(case, hits)
    result["warning"] = "结构化大模型生成未通过校验（" + "；".join(last_errors[:3]) + "），已回退到规则模板。"
    result["checks"] = check_report(result["report"], hits)
    return result
