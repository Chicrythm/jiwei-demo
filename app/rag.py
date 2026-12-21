"""P1：法规检索（BM25 + 逐条引用）。可选大模型生成带引用回答；离线时返回检索原文。"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jieba
from rank_bm25 import BM25Okapi

from .llm import LLMClient, LLMUnavailable

ROOT = Path(__file__).resolve().parents[1]
REG_JSONL = ROOT / "data" / "processed" / "regulations.jsonl"

jieba.setLogLevel(logging.ERROR)

STOPWORDS = set(
    "的了和与及在是对为等有关规定应当或者以及按照进行可以不得应当机关人员工作问题情形行为什么如何哪些哪几种怎样是否关于及其他们我们你们".split()
)
PUNCT_RE = re.compile(r"[\s，。；：、！？（）()\[\]【】《》“”‘’\"'—…·,.;:!?/\\|]+")


def tokenize(text: str) -> list[str]:
    text = PUNCT_RE.sub(" ", text or "")
    tokens = []
    for tok in jieba.lcut_for_search(text):
        tok = tok.strip()
        if not tok or tok in STOPWORDS:
            continue
        if len(tok) == 1 and not tok.isalnum():
            continue
        tokens.append(tok)
    return tokens


@dataclass
class Source:
    index: int
    doc_id: str
    title: str
    short_title: str
    article_no: str
    source_url: str
    text: str
    score: float

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class RegulationIndex:
    def __init__(self, path: Path = REG_JSONL):
        self.path = path
        if not path.exists():
            raise FileNotFoundError(f"缺少法规索引文件：{path}。请先运行 scripts/parse_regulations.py")
        self.records: list[dict] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.docs = self.records
        tokenized = [tokenize(f"{r['short_title']} {r['article_no']} {r['text']}") for r in self.records]
        # BM25Okapi 对空文档会报错，补一个占位 token
        self.tokenized = [t or ["_"] for t in tokenized]
        self.bm25 = BM25Okapi(self.tokenized)

    @property
    def doc_titles(self) -> list[tuple[str, str]]:
        seen = {}
        for r in self.records:
            seen.setdefault(r["doc_id"], r["short_title"])
        return list(seen.items())

    def search(self, query: str, k: int = 6, doc_ids: list[str] | None = None) -> list[Source]:
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self.bm25.get_scores(tokens)
        allowed = set(doc_ids) if doc_ids else None
        scored = []
        for idx, score in enumerate(scores):
            if allowed is not None and self.records[idx]["doc_id"] not in allowed:
                continue
            scored.append((float(score), idx))
        scored.sort(key=lambda x: x[0], reverse=True)
        out = []
        for rank, (score, idx) in enumerate(scored[:k], start=1):
            r = self.records[idx]
            out.append(
                Source(
                    index=rank,
                    doc_id=r["doc_id"],
                    title=r["title"],
                    short_title=r["short_title"],
                    article_no=r["article_no"],
                    source_url=r["source_url"],
                    text=r["text"],
                    score=round(score, 4),
                )
            )
        return out


def build_context(hits: list[Source]) -> str:
    parts = []
    for h in hits:
        text = re.sub(r"\s+", " ", h.text).strip()
        if len(text) > 1000:
            text = text[:1000] + "……"
        parts.append(f"[{h.index}]《{h.short_title}》{h.article_no}：{text}")
    return "\n\n".join(parts)


SYSTEM_PROMPT = """你是纪检监察业务辅助助手。你只能依据下面用户提供的法规条文片段回答，不得引用片段之外的法条，不得编造条款号或事实。
回答要求：
1. 先给简洁结论，再列依据和适用要点；
2. 每处结论后用 [编号] 标注所依据的片段；
3. 如果片段不足以回答，明确说“现有检索结果不足以支持结论”，并说明还需要查什么；
4. 这是演示辅助，不替代人工审核、定性量纪或官方法律意见；不要使用“已构成违纪”“应当给予处分”等最终定性表述。
5. 用中文回答，尽量简洁。"""


def answer_question(
    query: str,
    index: RegulationIndex,
    llm: LLMClient | None = None,
    k: int = 6,
    doc_ids: list[str] | None = None,
) -> dict[str, Any]:
    hits = index.search(query, k=k, doc_ids=doc_ids)
    result: dict[str, Any] = {
        "query": query,
        "hits": hits,
        "answer": None,
        "used_llm": False,
        "warning": None,
        "provider": llm.provider if llm else "offline",
    }
    if not hits or hits[0].score <= 0:
        result["answer"] = "未检索到相关的法规条文。建议换一个更具体的问题词，或确认本地法规索引是否已构建。"
        result["hits"] = []
        return result

    if llm and llm.provider != "offline":
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"问题：{query}\n\n可用的法规条文片段：\n{build_context(hits)}"},
        ]
        try:
            answer = llm.chat(messages, temperature=0.1, max_tokens=900)
            result["answer"] = answer
            result["used_llm"] = True
            cited = {int(x) for x in re.findall(r"\[(\d+)\]", answer)}
            if not cited:
                result["warning"] = "模型回答中没有出现 [编号] 引用，请逐条核对下方原文。"
            else:
                invalid = sorted(n for n in cited if n < 1 or n > len(hits))
                if invalid:
                    result["warning"] = f"模型引用了不存在的片段编号 {invalid}；请以检索原文为准。"
                else:
                    result["warning"] = "引用编号对应下方“检索原文”，请以原文为准。"
            return result
        except LLMUnavailable as exc:
            result["warning"] = f"{exc} 已改用离线检索结果。"

    # 离线/失败兜底：直接展示最相关条文
    fallback_lines = ["当前未调用大模型，以下是系统检索到的相关条文（离线检索结果）："]
    for h in hits[:3]:
        snippet = re.sub(r"\s+", " ", h.text).strip()
        if len(snippet) > 240:
            snippet = snippet[:240] + "……"
        fallback_lines.append(f"[{h.index}]《{h.short_title}》{h.article_no}：{snippet}")
    result["answer"] = "\n".join(fallback_lines)
    result["used_llm"] = False
    return result
