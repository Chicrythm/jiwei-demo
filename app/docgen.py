"""P3：初步核实情况报告草稿生成 + 规则化文书校核。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .llm import LLMClient, LLMUnavailable
from .rag import RegulationIndex, build_context

ROOT = Path(__file__).resolve().parents[1]
CLUES_PATH = ROOT / "data" / "raw" / "builtin" / "sample_clues.json"

SYSTEM_PROMPT = """你是纪检监察文书辅助起草助手。请根据给定事实和法规检索片段，起草“初步核实情况报告”的辅助草稿。
硬性要求：
1. 只能使用给定事实，不得编造时间、金额、人数、证据、身份等；缺失信息写“待核实”；
2. 对尚未认定的事实使用“反映”“初步核实发现”“待进一步核实”等表述，不写“已构成违纪”“应当给予处分”等定性量纪结论；
3. 引用法规必须只用用户给出的片段，用 [编号] 标注，不得编造条款；
4. 输出 Markdown，结构包括：标题、线索来源、初步核实情况、相关依据（供审核）、处理建议、说明；
5. 处理建议只能提出“继续核实/移交有关部门/依规依纪依法处理”等程序性建议；
6. 这是一份辅助草稿，需人工审核。用中文，语气克制，约 600-900 字。"""


def load_clues() -> list[dict[str, Any]]:
    return json.loads(CLUES_PATH.read_text(encoding="utf-8"))


def _deterministic_report(case: dict[str, Any], hits) -> str:
    lines = [
        f"# {case.get('title', '关于反映有关问题的初步核实情况报告')}",
        "",
        f"> 系统辅助起草稿，请核对事实、证据与法规依据后使用。",
        "",
        "## 一、线索来源",
        f"{case.get('source', '待核实')}，于 {case.get('received_date', '待核实')} 收到。反映对象：{case.get('subject', '待核实')}，{case.get('position', '待核实')}。",
        "",
        "## 二、初步核实情况",
        f"- **反映问题**：{case.get('allegation', '待核实')}",
        f"- **核实过程**：{case.get('verification', '待核实')}",
        f"- **初步发现**：{case.get('findings', '待核实')}",
        f"- **主要证据**：{case.get('evidence', '待核实')}",
        "",
        "## 三、相关法规检索（供审核参考）",
    ]
    if hits:
        for h in hits:
            snippet = re.sub(r"\s+", " ", h.text).strip()
            if len(snippet) > 220:
                snippet = snippet[:220] + "……"
            lines.append(f"- [{h.index}]《{h.short_title}》{h.article_no}：{snippet}")
    else:
        lines.append("- 未检索到相关法规条文，请人工核对。")
    lines += [
        "",
        "## 四、处理建议",
        "建议对上述反映的问题继续开展核实，按规定履行审批和请示报告程序；对核实发现的问题，依规依纪依法处理。具体处理意见以有权机关审查认定为准。",
        "",
        "## 五、说明",
        case.get("notes", "本报告为系统辅助起草稿，请结合原始材料核对后使用。"),
    ]
    return "\n".join(lines)


def generate_report(
    case: dict[str, Any],
    index: RegulationIndex,
    llm: LLMClient | None = None,
    k: int = 5,
) -> dict[str, Any]:
    query = " ".join(
        str(case.get(k, ""))
        for k in ["allegation", "verification", "findings", "title"]
    )
    hits = index.search(query, k=k)
    result: dict[str, Any] = {
        "report": None,
        "hits": hits,
        "used_llm": False,
        "warning": None,
        "checks": None,
    }
    if llm and llm.provider != "offline" and hits:
        facts = "\n".join(
            f"- {label}：{case.get(key, '待核实')}"
            for label, key in [
                ("线索来源", "source"),
                ("收到日期", "received_date"),
                ("反映对象", "subject"),
                ("单位职务", "position"),
                ("反映问题", "allegation"),
                ("核实过程", "verification"),
                ("初步发现", "findings"),
                ("主要证据", "evidence"),
            ]
        )
        try:
            report = llm.chat(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"案件事实：\n{facts}\n\n可用的法规检索片段（只能用这些）：\n{build_context(hits)}\n\n请起草报告草稿。",
                    },
                ],
                temperature=0.2,
                max_tokens=1800,
            )
            result["report"] = report
            result["used_llm"] = True
        except LLMUnavailable as exc:
            result["warning"] = f"{exc} 已使用标准模板。"
    if result["report"] is None:
        result["report"] = _deterministic_report(case, hits)
        if result["warning"] is None:
            result["warning"] = "当前使用标准模板草稿，未调用模型生成。"
    result["checks"] = check_report(result["report"], hits)
    return result


def check_report(report: str, hits) -> list[str]:
    """规则化校核，不替代人工审核。"""
    issues: list[str] = []
    required = ["线索来源", "初步核实", "处理建议"]
    for word in required:
        if word not in report:
            issues.append(f"缺少“{word}”要素。")
    if not re.search(r"\[[0-9]+\]", report):
        issues.append("正文未出现 [编号] 引用；请核对是否遗漏法规依据。")
    cited = {int(x) for x in re.findall(r"\[(\d+)\]", report)}
    if cited and hits:
        invalid = sorted(n for n in cited if n < 1 or n > len(hits))
        if invalid:
            issues.append(f"引用了不存在的检索片段编号：{invalid}。")
    if re.search(r"构成违纪|已构成|应当给予.{0,8}处分|开除党籍", report):
        issues.append("出现定性量纪式表述；辅助草稿应使用“待核实”“建议依规依纪依法处理”等程序性表述。")
    if "待核实" not in report and "初步" not in report:
        issues.append("未看到待核实/初步表述，请检查事实认定是否过早。")
    if not issues:
        issues.append("未发现明显格式问题；仍需人工核对事实、证据与条款。")
    return issues


def export_docx(markdown_text: str, path: Path) -> bool:
    """可选导出 .docx；python-docx 未安装时返回 False。"""
    try:
        from docx import Document
    except Exception:
        return False
    doc = Document()
    for raw_line in markdown_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif line.startswith(">"):
            doc.add_paragraph(line.lstrip("> ").strip())
        else:
            doc.add_paragraph(line)
    doc.save(str(path))
    return True
