"""生成明确标注为虚构的监督业务数据（仅供本地 demo）。

输出：
  data/raw/synthetic/persons.csv
  data/raw/synthetic/benefit_payments.csv
  data/raw/synthetic/injected_patterns.json
  data/raw/synthetic/sample_clues.json

数据不含真实人员、身份证号、手机号、银行账号；所有姓名、账号均为程序生成的虚构值。
"""
from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "synthetic"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20261218
rng = random.Random(SEED)

SURNAMES = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴", "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗", "梁", "宋", "郑", "谢", "韩", "唐", "冯", "于", "董", "萧"]
GIVEN_1 = ["桂", "秀", "建", "国", "丽", "敏", "志", "强", "小", "春", "文", "华", "玉", "明", "海", "青", "云", "晓", "德", "永"]
GIVEN_2 = ["兰", "英", "华", "芳", "军", "平", "刚", "涛", "梅", "娟", "明", "强", "丽", "敏", "静", "军", "红", "霞", "勇", "新"]

VILLAGES = ["青石镇青山村", "青石镇河湾村", "青石镇石桥村", "青石镇柳阳村", "青石镇云岭村"]
APPROVERS = ["王强", "李敏", "周涛", "陈丽", "赵磊"]

PROJECTS = [
    # name, amount range, payment dates, eligibility probability
    ("耕地地力保护补贴", 120, 480, [date(2026, 6, 15)], 0.92),
    ("稻谷目标价格补贴", 80, 350, [date(2026, 5, 20)], 0.70),
    ("农村低保金", 600, 1500, [date(2026, 3, 15), date(2026, 6, 15)], 0.16),
    ("危房改造补助", 18000, 35000, [date(2026, 4, 10)], 0.04),
]


def make_name() -> str:
    return rng.choice(SURNAMES) + rng.choice(GIVEN_1) + rng.choice(GIVEN_2)


def make_account() -> str:
    return "6222" + "".join(str(rng.randint(0, 9)) for _ in range(12))


def main() -> None:
    n_persons = 320
    persons = []
    used_accounts: set[str] = set()
    for i in range(1, n_persons + 1):
        account = make_account()
        while account in used_accounts:
            account = make_account()
        used_accounts.add(account)
        persons.append(
            {
                "person_id": f"P{i:04d}",
                "name": make_name(),
                "id_card_masked": "X" * 14 + f"{rng.randint(0, 9999):04d}",
                "village": rng.choice(VILLAGES),
                "phone_masked": "1" + "3" + "*" * 8 + f"{rng.randint(0, 999):03d}",
                "status": "正常",
                "death_date": "",
                "bank_account": account,
            }
        )

    payments = []
    pid = 0
    for person in persons:
        for project, lo, hi, dates, prob in PROJECTS:
            if rng.random() > prob:
                continue
            amount = rng.randint(lo, hi)
            for pay_date in dates:
                pid += 1
                payments.append(
                    {
                        "payment_id": f"PY2026-{pid:06d}",
                        "person_id": person["person_id"],
                        "project": project,
                        "amount": amount,
                        "pay_date": pay_date.isoformat(),
                        "bank_account": person["bank_account"],
                        "approver": rng.choice(APPROVERS),
                    }
                )

    # 1) 注入“死亡后继续领取”：8 人，死亡日期早于其部分/全部支付日期
    candidates = [p for p in persons if any(pay["person_id"] == p["person_id"] for pay in payments)]
    deceased_anomaly = rng.sample(candidates, 8)
    injected_deceased = []
    for p in deceased_anomaly:
        death = date(2024, 6, 1) + timedelta(days=rng.randint(0, 560))
        p["status"] = "死亡"
        p["death_date"] = death.isoformat()
        pay_ids = [pay["payment_id"] for pay in payments if pay["person_id"] == p["person_id"] and pay["pay_date"] > death.isoformat()]
        injected_deceased.append({"person_id": p["person_id"], "death_date": death.isoformat(), "payment_ids": pay_ids})

    # 正常死亡：4 人，死亡日期晚于其最后一笔支付，不触发规则
    normal_candidates = [p for p in persons if p["status"] == "正常" and any(pay["person_id"] == p["person_id"] for pay in payments)]
    for p in rng.sample(normal_candidates, 4):
        last = max(pay["pay_date"] for pay in payments if pay["person_id"] == p["person_id"])
        p["status"] = "死亡"
        p["death_date"] = (date.fromisoformat(last) + timedelta(days=rng.randint(1, 40))).isoformat()

    # 2) 注入“同一人同一项目同一日期同一金额”重复支付：6 组
    normal_pays = [pay for pay in payments if pay["pay_date"] >= "2026-01-01"]
    duplicated_rows = []
    used_keys = set()
    attempts = 0
    while len(duplicated_rows) < 6 and attempts < 500:
        attempts += 1
        row = rng.choice(normal_pays)
        key = (row["person_id"], row["project"], row["pay_date"], row["amount"])
        if key in used_keys:
            continue
        used_keys.add(key)
        pid += 1
        dup = dict(row) | {"payment_id": f"PY2026-{pid:06d}"}
        payments.append(dup)
        duplicated_rows.append({"key": list(key), "payment_ids": [row["payment_id"], dup["payment_id"]]})

    # 3) 注入“多个不同人员共用同一银行账号”：4 个账号，每个账号由 3 人共用
    shared_accounts = []
    eligible = [p for p in persons if p["status"] == "正常"]
    for owner in rng.sample(eligible, 4):
        peers = [p for p in eligible if p["person_id"] != owner["person_id"] and p["village"] == owner["village"]]
        if len(peers) < 2:
            continue
        chosen = rng.sample(peers, 2)
        ids = [owner["person_id"]] + [p["person_id"] for p in chosen]
        for pay in payments:
            if pay["person_id"] in ids:
                pay["bank_account"] = owner["bank_account"]
        shared_accounts.append({"bank_account": owner["bank_account"], "person_ids": ids})

    # 3b) 正常但会命中“共用账户”规则的情形（如家庭成员共用账号），用于演示人工核实和误报
    context_shared_accounts = []
    shared_people = {pid for item in shared_accounts for pid in item["person_ids"]}
    normal_pool = [p for p in eligible if p["person_id"] not in shared_people]
    for owner in rng.sample(normal_pool, 1):
        peers = [
            p for p in normal_pool
            if p["person_id"] != owner["person_id"] and p["village"] == owner["village"]
        ]
        if not peers:
            continue
        peer = rng.choice(peers)
        ids = [owner["person_id"], peer["person_id"]]
        for pay in payments:
            if pay["person_id"] in ids:
                pay["bank_account"] = owner["bank_account"]
        context_shared_accounts.append({"bank_account": owner["bank_account"], "person_ids": ids, "note": "疑似家庭成员共用账户，非注入异常"})

    # 写文件
    persons_fields = ["person_id", "name", "id_card_masked", "village", "phone_masked", "status", "death_date", "bank_account"]
    with (OUT / "persons.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=persons_fields)
        writer.writeheader()
        writer.writerows(persons)

    pay_fields = ["payment_id", "person_id", "project", "amount", "pay_date", "bank_account", "approver"]
    payments.sort(key=lambda x: (x["pay_date"], x["payment_id"]))
    with (OUT / "benefit_payments.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=pay_fields)
        writer.writeheader()
        writer.writerows({k: r[k] for k in pay_fields} for r in payments)

    patterns = {
        "seed": SEED,
        "synthetic_notice": "全部为程序生成的虚构数据，不对应任何真实人员或事件。",
        "n_persons": len(persons),
        "n_payments": len(payments),
        "injected": {
            "deceased_payments": injected_deceased,
            "duplicate_payments": duplicated_rows,
            "shared_accounts": shared_accounts,
            "context_shared_accounts": context_shared_accounts,
        },
    }
    (OUT / "injected_patterns.json").write_text(json.dumps(patterns, ensure_ascii=False, indent=2), encoding="utf-8")

    sample_clues = [
        {
            "clue_id": "SL-2026-001",
            "title": "关于反映青石镇青山村村委会主任张某有关问题的初步核实情况报告",
            "subject": "张某",
            "position": "青石镇青山村村委会主任",
            "source": "群众实名举报",
            "received_date": "2026-05-12",
            "allegation": "群众反映，2026年耕地地力保护补贴发放中，张某的岳父已于2025年去世，但仍在补贴发放名单中；同时，该村部分补贴名单未在村务公开栏公示。",
            "verification": "核查组调取了镇财政所2026年耕地地力保护补贴发放明细，与公安户籍、民政殡葬信息进行比对；走访了部分村民并查阅了村务公开台账。",
            "findings": "经比对，张某岳父名下2026年仍收到耕地地力保护补贴2笔，合计360元；村务公开栏未发现2026年耕地地力保护补贴发放名单的公示记录。",
            "evidence": "1. 镇财政所补贴发放明细（复制件）；2. 公安户籍信息比对表；3. 民政殡葬信息查询记录；4. 走访村民谈话记录3份；5. 村务公开台账照片。",
            "notes": "以上为合成案例，用于演示文书草拟和法规检索，不代表真实事实或定性结论。",
        },
        {
            "clue_id": "SL-2026-002",
            "title": "关于反映青石镇河湾村党支部书记李某有关问题的初步核实情况报告",
            "subject": "李某",
            "position": "青石镇河湾村党支部书记",
            "source": "巡察移交",
            "received_date": "2026-04-08",
            "allegation": "巡察反馈指出，河湾村2025年度农村低保金发放名单中存在个别已死亡人员，且部分低保对象长期外出，资格审核不严。",
            "verification": "核查组调取了2025年度农村低保金发放台账，对名单中的人员逐人比对生存状态、户籍信息和家庭收入情况。",
            "findings": "初步比对发现2名人员死亡后仍有低保金发放记录，另有1户家庭收入明显超过低保标准，村评议记录不完整。",
            "evidence": "1. 2025年度低保金发放台账；2. 户籍、殡葬信息比对表；3. 入户核查记录；4. 村低保评议会议记录（缺失部分）。",
            "notes": "以上为合成案例，用于演示文书草拟和法规检索，不代表真实事实或定性结论。",
        },
    ]
    (OUT / "sample_clues.json").write_text(json.dumps(sample_clues, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "persons": len(persons),
        "payments": len(payments),
        "deceased_persons_flagged": sum(1 for p in persons if p["status"] == "死亡"),
        "injected_deceased_groups": len(injected_deceased),
        "injected_duplicate_groups": len(duplicated_rows),
        "injected_shared_accounts": len(shared_accounts),
        "context_shared_accounts": len(context_shared_accounts),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
