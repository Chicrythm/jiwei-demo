"""离线自检：不依赖大模型，验证数据、检索、SQL、规则和模板文书。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.anomaly import deterministic_brief, run_rules, self_check, rule_stats  # noqa: E402
from app.docgen import _deterministic_report, check_report, load_clues  # noqa: E402
from app.llm import LLMClient  # noqa: E402
from app.rag import RegulationIndex, answer_question  # noqa: E402
from app.text2sql import EXAMPLES, ask as ask_sql, execute_sql, match_example  # noqa: E402

index = RegulationIndex()
print("regulations:", len(index.records), "docs:", len(index.doc_titles))
meta = json.loads((ROOT / "data" / "processed" / "regulations_meta.json").read_text(encoding="utf-8"))
for m in meta:
    print("  ", m["short_title"], m["n_articles"])

print("\n--- RAG ---")
for q in ["党员违纪的处分种类有哪些？", "监督执纪工作规则对问题线索处置方式是怎么规定的？", "监察机关调查中调取电子数据的要求"]:
    res = answer_question(q, index, llm=LLMClient("offline"), k=4)
    print("Q:", q, "hits:", [(h.short_title, h.article_no, h.score) for h in res["hits"][:3]])
    print("   preview:", (res["answer"] or "")[:120].replace("\n", " "))

print("\n--- SQL examples ---")
for ex in EXAMPLES:
    df = execute_sql(ex["sql"])
    print(f"{len(df):>3} rows | {ex['question']}")

llm = LLMClient("offline")
res = ask_sql("哪些人去世后仍在领取补贴", llm=llm)
print("ask offline:", res["method"], "rows:", 0 if res["df"] is None else len(res["df"]), "warning:", res["warning"])
if res["df"] is not None:
    print(res["df"].head(3).to_string(index=False))

print("\n--- rules ---")
results = run_rules()
for rid, df in results.items():
    print(rid, len(df), rule_stats(df))
print("self-check:", json.dumps(self_check(results), ensure_ascii=False, indent=2))
print(deterministic_brief(results)[:500])

print("\n--- doc ---")
clue = load_clues()[0]
doc = _deterministic_report(clue, index.search(clue["allegation"] + " " + clue["findings"], k=5))
print("report chars:", len(doc), "issues:", check_report(doc, index.search(clue["allegation"], k=5)))
print(doc[:300].replace("\n", " | "))
print("\nOK")
