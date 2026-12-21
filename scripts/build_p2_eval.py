"""构建 P2 语义层 40 题评测集（问题 + 标准 QueryPlan + 标准 SQL/行数）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.semantic import compile_plan, load_layer, validate_plan  # noqa: E402
from app.text2sql import execute_sql  # noqa: E402

OUT = ROOT / "data" / "eval" / "p2_semantic_eval.jsonl"
OUT.parent.mkdir(parents=True, exist_ok=True)

layer = load_layer()


def P(domain, metrics, dimensions=None, filters=None, sort=None, limit=None):
    plan = {
        "domain": domain,
        "metrics": metrics,
        "dimensions": dimensions or [],
        "filters": filters or {},
    }
    if sort:
        plan["sort"] = sort
    if limit is not None:
        plan["limit"] = limit
    return plan


CASES = [
    # ---------------- benefit (20) ----------------
    ("B01", "各村补贴发放总金额最高的3个村", P("benefit", ["benefit_total_amount"], ["village"], sort={"field": "benefit_total_amount", "direction": "desc"}, limit=3)),
    ("B02", "各村补贴发放的笔数", P("benefit", ["payment_count"], ["village"])),
    ("B03", "各村领取补贴的人数", P("benefit", ["person_count"], ["village"])),
    ("B04", "各村死亡后仍领取补贴的人数", P("benefit", ["deceased_person_count"], ["village"])),
    ("B05", "各村死亡后仍领取补贴的金额", P("benefit", ["deceased_amount"], ["village"])),
    ("B06", "各补贴项目的发放总金额", P("benefit", ["benefit_total_amount"], ["project"])),
    ("B07", "各补贴项目的发放笔数", P("benefit", ["payment_count"], ["project"])),
    ("B08", "各补贴项目的领取人数", P("benefit", ["person_count"], ["project"])),
    ("B09", "各补贴项目死亡后领取的笔数", P("benefit", ["deceased_payment_count"], ["project"])),
    ("B10", "各补贴项目死亡后领取的金额", P("benefit", ["deceased_amount"], ["project"])),
    ("B11", "各月补贴发放总金额", P("benefit", ["benefit_total_amount"], ["month"])),
    ("B12", "各月补贴发放的笔数", P("benefit", ["payment_count"], ["month"])),
    ("B13", "补贴发放总金额是多少", P("benefit", ["benefit_total_amount"])),
    ("B14", "补贴发放的总笔数", P("benefit", ["payment_count"])),
    ("B15", "死亡后仍领取补贴的金额合计", P("benefit", ["deceased_amount"])),
    ("B16", "死亡后仍领取补贴的人数", P("benefit", ["deceased_person_count"])),
    ("B17", "平均每笔补贴发放金额", P("benefit", ["avg_amount"])),
    ("B18", "农村低保金的发放总金额", P("benefit", ["benefit_total_amount"], filters={"project": "农村低保金"})),
    ("B19", "青石镇青山村的补贴发放笔数", P("benefit", ["payment_count"], filters={"village": "青石镇青山村"})),
    ("B20", "2026年3月各村的补贴发放金额", P("benefit", ["benefit_total_amount"], ["village"], filters={"month": "2026-03"})),
    # ---------------- procurement (20) ----------------
    ("P01", "政府采购预算总额最高的5个省份", P("procurement", ["budget_total_wan"], ["province"], sort={"field": "budget_total_wan", "direction": "desc"}, limit=5)),
    ("P02", "各省政府采购项目数量", P("procurement", ["project_count"], ["province"])),
    ("P03", "各省政府采购平均预算", P("procurement", ["avg_budget_wan"], ["province"])),
    ("P04", "各省政府采购项目的最高预算", P("procurement", ["max_budget_wan"], ["province"])),
    ("P05", "各采购阶段的项目数量", P("procurement", ["project_count"], ["phase"])),
    ("P06", "各采购阶段的预算总额", P("procurement", ["budget_total_wan"], ["phase"])),
    ("P07", "各采购阶段的平均预算", P("procurement", ["avg_budget_wan"], ["phase"])),
    ("P08", "各行业的采购项目数量", P("procurement", ["project_count"], ["industry"])),
    ("P09", "各行业的采购预算总额", P("procurement", ["budget_total_wan"], ["industry"])),
    ("P10", "各行业的平均预算", P("procurement", ["avg_budget_wan"], ["industry"])),
    ("P11", "各信息化类型的项目数量", P("procurement", ["project_count"], ["it_type"])),
    ("P12", "各信息化类型的预算总额", P("procurement", ["budget_total_wan"], ["it_type"])),
    ("P13", "各信息化类型的平均预算", P("procurement", ["avg_budget_wan"], ["it_type"])),
    ("P14", "政府采购项目总数", P("procurement", ["project_count"])),
    ("P15", "政府采购预算总额", P("procurement", ["budget_total_wan"])),
    ("P16", "政府采购项目的平均预算", P("procurement", ["avg_budget_wan"])),
    ("P17", "北京市政府采购项目数量", P("procurement", ["project_count"], filters={"province": "北京"})),
    ("P18", "中标公示阶段的政府采购预算总额", P("procurement", ["budget_total_wan"], filters={"phase": "中标公示"})),
    ("P19", "文化行业的政府采购项目数量", P("procurement", ["project_count"], filters={"industry": "文化"})),
    ("P20", "数字化转型项目的预算总额", P("procurement", ["budget_total_wan"], filters={"it_type": "数字化转型"})),
]


def main() -> None:
    lines = []
    for cid, question, gold_plan in CASES:
        plan = validate_plan(gold_plan, layer)
        sql = compile_plan(plan, layer)
        df = execute_sql(sql)
        lines.append({
            "id": cid,
            "question": question,
            "gold_plan": plan,
            "gold_sql": sql,
            "gold_row_count": int(len(df)),
        })
    with OUT.open("w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"wrote {len(lines)} cases -> {OUT}")
    for line in lines:
        print(line["id"], line["gold_row_count"], line["question"])


if __name__ == "__main__":
    main()
