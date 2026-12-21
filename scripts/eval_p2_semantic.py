"""P2 语义层评测：逐题跑模型 QueryPlan，比较执行结果与标准结果（结果级全等）。

用法：
  python scripts/eval_p2_semantic.py [--model qwen2.5-coder:3b] [--limit N]
输出：
  data/eval/p2_semantic_results.jsonl
  data/eval/p2_semantic_summary.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.llm import LLMClient  # noqa: E402
from app.semantic import compile_plan, load_layer, query_semantic  # noqa: E402
from app.text2sql import execute_sql  # noqa: E402

EVAL_FILE = ROOT / "data" / "eval" / "p2_semantic_eval.jsonl"


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if df.empty:
        return df.sort_index(axis=1)
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].round(2)
    df = df[sorted(df.columns)]
    return df.sort_values(by=list(df.columns), kind="mergesort").reset_index(drop=True)


def frames_equal(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    if set(a.columns) != set(b.columns):
        return False
    a2, b2 = normalize(a), normalize(b)
    if len(a2) != len(b2):
        return False
    try:
        pd.testing.assert_frame_equal(a2.astype(str), b2.astype(str), check_dtype=False)
        return True
    except AssertionError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=None, help="覆盖 OLLAMA_MODEL（用于实验不同模型）")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 题（0=全部）")
    args = parser.parse_args()

    layer = load_layer()
    llm = LLMClient("ollama")
    if llm.provider != "ollama" or not llm.available:
        print("Ollama 模型不可用：", llm.status())
        sys.exit(1)
    if args.model:
        llm.model = args.model
        llm.provider = "ollama"
    tag = llm.model.replace(":", "-").replace("/", "-")
    out_file = ROOT / "data" / "eval" / f"p2_semantic_results_{tag}.jsonl"
    summary_file = ROOT / "data" / "eval" / f"p2_semantic_summary_{tag}.json"

    cases = [json.loads(line) for line in EVAL_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.limit:
        cases = cases[: args.limit]

    results = []
    started = time.time()
    for case in cases:
        gold_df = execute_sql(case["gold_sql"])
        t0 = time.time()
        res = query_semantic(case["question"], llm, layer, max_retries=2)
        elapsed = round(time.time() - t0, 2)
        ok = res.get("df") is not None and res.get("error") is None and frames_equal(gold_df, res["df"])
        row = {
            "id": case["id"],
            "question": case["question"],
            "success": bool(ok),
            "elapsed_s": elapsed,
            "attempts": res.get("attempts"),
            "error": res.get("error"),
            "plan": res.get("plan"),
            "sql": res.get("sql"),
            "gold_plan": case["gold_plan"],
            "raw": res.get("raw"),
        }
        results.append(row)
        print(f"{case['id']:>3} {'PASS' if ok else 'FAIL'} {elapsed:6.2f}s {case['question']}  {res.get('error') or ''}")

    total = len(results)
    passed = sum(1 for r in results if r["success"])
    benefit = [r for r in results if r["id"].startswith("B")]
    procurement = [r for r in results if r["id"].startswith("P")]
    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model": llm.model,
        "provider": llm.provider,
        "total": total,
        "passed": passed,
        "exact_rate": round(passed / total, 4) if total else 0,
        "gate_80pct": (passed / total >= 0.8) if total else False,
        "benefit": {
            "total": len(benefit),
            "passed": sum(1 for r in benefit if r["success"]),
            "exact_rate": round(sum(1 for r in benefit if r["success"]) / len(benefit), 4) if benefit else 0,
        },
        "procurement": {
            "total": len(procurement),
            "passed": sum(1 for r in procurement if r["success"]),
            "exact_rate": round(sum(1 for r in procurement if r["success"]) / len(procurement), 4) if procurement else 0,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    out_file.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n", encoding="utf-8")
    summary_file.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nSUMMARY:", json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
