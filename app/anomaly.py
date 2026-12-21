"""P4：规则筛查 + 可选大模型生成核查提示（合成数据，仅作线索辅助）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from .llm import LLMClient, LLMUnavailable

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "jiwei_demo.duckdb"
PATTERNS_PATH = ROOT / "data" / "raw" / "synthetic" / "injected_patterns.json"

RULES: list[dict[str, str]] = [
    {
        "id": "R1",
        "name": "死亡后继续领取",
        "risk": "高",
        "description": "人员死亡日期之后仍有补贴发放记录。",
        "advice": "核对死亡证明、户籍注销记录、补贴发放台账及实际领取人；确认是否存在冒领、代领或审核不严。",
        "sql": """SELECT payment_id, person_id, name, village, project, amount, pay_date,
       death_date, bank_account, approver
FROM benefit_payment_details
WHERE death_date IS NOT NULL
  AND pay_date > death_date
ORDER BY pay_date, person_id""",
    },
    {
        "id": "R2",
        "name": "疑似重复发放",
        "risk": "中",
        "description": "同一人员、同一项目、同一发放日期、同一金额出现多笔记录。",
        "advice": "核对是否重复申报、重复发放，或是否属于分笔补发、合并发放等合理情形。",
        "sql": """WITH flagged AS (
    SELECT *,
           COUNT(*) OVER (PARTITION BY person_id, project, pay_date, amount) AS group_count
    FROM benefit_payment_details
)
SELECT payment_id, person_id, name, village, project, amount, pay_date,
       bank_account, approver, group_count
FROM flagged
WHERE group_count > 1
ORDER BY person_id, pay_date, payment_id""",
    },
    {
        "id": "R3",
        "name": "多人共用银行账号",
        "risk": "中",
        "description": "同一银行账号被多个不同人员使用。",
        "advice": "核对账户实际控制人、家庭关系、代领授权等；家庭成员共用账户可能属于正常情形，这是需要人工排除的弱信号。",
        "sql": """WITH flagged AS (
    SELECT *,
           COUNT(DISTINCT person_id) OVER (PARTITION BY bank_account) AS account_person_count
    FROM benefit_payment_details
)
SELECT payment_id, person_id, name, village, project, amount, pay_date,
       bank_account, approver, account_person_count
FROM flagged
WHERE account_person_count > 1
ORDER BY bank_account, person_id, pay_date""",
    },
]


def run_rules() -> dict[str, pd.DataFrame]:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        out = {}
        for rule in RULES:
            out[rule["id"]] = con.execute(rule["sql"]).fetchdf()
        return out
    finally:
        con.close()


def rule_stats(df: pd.DataFrame) -> dict[str, Any]:
    stats: dict[str, Any] = {"rows": len(df)}
    if df.empty:
        return stats
    if "person_id" in df.columns:
        stats["persons"] = int(df["person_id"].nunique())
    if "amount" in df.columns:
        stats["amount_sum"] = round(float(df["amount"].sum()), 2)
    if "bank_account" in df.columns:
        stats["accounts"] = int(df["bank_account"].nunique())
    return stats


def self_check(results: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """和合成数据的注入模式核对，仅验证规则链路，不代表真实场景检出率。"""
    patterns = json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))
    inj = patterns["injected"]
    checks: dict[str, Any] = {}

    r1 = results.get("R1", pd.DataFrame())
    inj_r1_pays = {pid for p in inj["deceased_payments"] for pid in p["payment_ids"]}
    flagged_r1 = set(r1["payment_id"]) if not r1.empty else set()
    checks["R1"] = {
        "injected_payments": len(inj_r1_pays),
        "flagged_payments": len(flagged_r1),
        "recall": round(len(flagged_r1 & inj_r1_pays) / len(inj_r1_pays), 3) if inj_r1_pays else None,
    }

    r2 = results.get("R2", pd.DataFrame())
    inj_r2 = {tuple([k[0], k[1], k[2], float(k[3])]) for item in inj["duplicate_payments"] for k in [item["key"]]}
    flagged_r2 = set()
    if not r2.empty:
        r2_norm = r2[["person_id", "project", "pay_date", "amount"]].copy()
        r2_norm["pay_date"] = pd.to_datetime(r2_norm["pay_date"]).dt.strftime("%Y-%m-%d")
        for row in r2_norm.itertuples(index=False):
            flagged_r2.add((row.person_id, row.project, row.pay_date, float(row.amount)))
    checks["R2"] = {
        "injected_groups": len(inj_r2),
        "flagged_groups": len(flagged_r2),
        "recall": round(len(flagged_r2 & inj_r2) / len(inj_r2), 3) if inj_r2 else None,
    }

    r3 = results.get("R3", pd.DataFrame())
    inj_r3 = {item["bank_account"] for item in inj["shared_accounts"]}
    benign_r3 = {item["bank_account"] for item in inj.get("context_shared_accounts", [])}
    flagged_r3 = set(r3["bank_account"].astype(str)) if not r3.empty else set()
    checks["R3"] = {
        "injected_accounts": len(inj_r3),
        "benign_looking_accounts": len(benign_r3),
        "flagged_accounts": len(flagged_r3),
        "recall": round(len(flagged_r3 & inj_r3) / len(inj_r3), 3) if inj_r3 else None,
        "flagged_precision_vs_injected": round(len(flagged_r3 & inj_r3) / len(flagged_r3), 3) if flagged_r3 else None,
    }
    return checks


def _sample_rows(df: pd.DataFrame, n: int = 3) -> str:
    if df.empty:
        return "无"
    cols = [c for c in ["payment_id", "name", "village", "project", "amount", "pay_date", "death_date", "bank_account"] if c in df.columns]
    lines = []
    for _, row in df.head(n).iterrows():
        lines.append("；".join(f"{c}={row[c]}" for c in cols))
    return "\n".join(lines)


def deterministic_brief(results: dict[str, pd.DataFrame]) -> str:
    lines = ["### 规则筛查结果与核查提示（离线模板，未调用大模型）", ""]
    for rule in RULES:
        df = results.get(rule["id"], pd.DataFrame())
        stats = rule_stats(df)
        if df.empty:
            lines.append(f"- **{rule['name']}**：未命中。")
            continue
        amount = f"，涉及金额约 {stats.get('amount_sum', 0):,.2f} 元" if "amount_sum" in stats else ""
        persons = f"，涉及 {stats['persons']} 人" if "persons" in stats else ""
        accounts = f"，涉及 {stats['accounts']} 个账号" if "accounts" in stats else ""
        lines.append(f"- **{rule['name']}**：命中 {stats['rows']} 条{persons}{accounts}{amount}。")
        lines.append(f"  - 核查建议：{rule['advice']}")
    lines.append("")
    lines.append("> 以上仅为规则命中的线索提示；异常不等于违纪违法，需结合原始材料逐条核实，不得据此直接定性。")
    return "\n".join(lines)


def llm_brief(results: dict[str, pd.DataFrame], llm: LLMClient | None) -> dict[str, Any]:
    deterministic = deterministic_brief(results)
    if not llm or llm.provider == "offline":
        return {"text": deterministic, "used_llm": False, "warning": "离线模式，使用模板摘要。"}
    parts = []
    for rule in RULES:
        df = results.get(rule["id"], pd.DataFrame())
        stats = rule_stats(df)
        parts.append(
            f"{rule['name']}：命中 {stats['rows']} 条"
            + (f"，涉及 {stats['persons']} 人" if "persons" in stats else "")
            + (f"，涉及 {stats['accounts']} 个账号" if "accounts" in stats else "")
            + (f"，金额合计约 {stats['amount_sum']} 元" if "amount_sum" in stats else "")
            + "。"
        )
    prompt = """你是纪检监察数据分析辅助助手。根据下面的规则命中统计，写一份不超过 250 字的中文“线索核查提示”。
要求：
1. 只使用给出的统计数字，不要编造事实、人员或金额；不要逐条列出样本；
2. 按三条规则分点，每点写“命中数量 + 一句核查方向”；
3. 不要作“违纪违法”定性；最后提醒“异常不等于违纪，需人工核实”；
4. 直接输出正文，不要重复题目，不要输出表格。"""
    try:
        text = llm.chat(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": "\n".join(parts)},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        return {"text": text, "used_llm": True, "warning": "AI 摘要仅基于合成规则命中统计，必须逐条核对原始记录。"}
    except LLMUnavailable as exc:
        return {"text": deterministic, "used_llm": False, "warning": f"{exc} 已使用离线模板摘要。"}
