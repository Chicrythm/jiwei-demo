"""构建本地 DuckDB 演示库。

表：
  procurement_projects  公开政府采购项目（来源：ccgp_data.json）
  persons               合成人员（虚构）
  benefit_payments      合成惠民补贴发放记录（虚构）
视图：
  benefit_payment_details  发放记录 + 人员信息
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
DB_PATH = PROC / "jiwei_demo.duckdb"
PROC.mkdir(parents=True, exist_ok=True)


def parse_budget(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(value))
    return float(m.group(1)) if m else None


def load_procurement() -> pd.DataFrame:
    raw = json.loads((RAW / "procurement" / "ccgp_data.json").read_text(encoding="utf-8"))
    df = pd.DataFrame(raw["projects"])
    keep = ["id", "title", "url", "industry", "province", "phase", "budget", "agency", "agent", "date", "isIT", "itType", "isMinistry", "winner"]
    for col in keep:
        if col not in df.columns:
            df[col] = None
    df = df[keep].copy()
    df["budget_wan"] = df["budget"].map(parse_budget)
    df = df.rename(columns={"isIT": "is_it", "itType": "it_type", "isMinistry": "is_ministry"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["is_it"] = df["is_it"].astype("boolean")
    df["is_ministry"] = df["is_ministry"].astype("boolean")
    return df[["id", "title", "url", "industry", "province", "phase", "budget_wan", "agency", "agent", "date", "is_it", "it_type", "is_ministry", "winner"]]


def load_persons() -> pd.DataFrame:
    df = pd.read_csv(RAW / "synthetic" / "persons.csv", dtype=str)
    df["death_date"] = pd.to_datetime(df["death_date"], errors="coerce").dt.date
    return df


def load_payments() -> pd.DataFrame:
    df = pd.read_csv(
        RAW / "synthetic" / "benefit_payments.csv",
        dtype={
            "payment_id": str,
            "person_id": str,
            "project": str,
            "bank_account": str,
            "approver": str,
        },
    )
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["pay_date"] = pd.to_datetime(df["pay_date"], errors="coerce").dt.date
    return df


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    con.execute("DROP VIEW IF EXISTS benefit_payment_details")
    for t in ["procurement_projects", "benefit_payments", "persons"]:
        con.execute(f"DROP TABLE IF EXISTS {t}")

    proc = load_procurement()
    persons = load_persons()
    payments = load_payments()

    con.register("df_proc", proc)
    con.execute("""
        CREATE TABLE procurement_projects AS
        SELECT
            id, title, url, industry, province, phase,
            CAST(budget_wan AS DOUBLE) AS budget_wan,
            agency, agent, CAST(date AS DATE) AS date,
            CAST(is_it AS BOOLEAN) AS is_it,
            it_type, CAST(is_ministry AS BOOLEAN) AS is_ministry, winner
        FROM df_proc
    """)
    con.unregister("df_proc")

    con.register("df_persons", persons)
    con.execute("""
        CREATE TABLE persons AS
        SELECT
            person_id, name, id_card_masked, village, phone_masked,
            status, CAST(death_date AS DATE) AS death_date, bank_account
        FROM df_persons
    """)
    con.unregister("df_persons")

    con.register("df_payments", payments)
    con.execute("""
        CREATE TABLE benefit_payments AS
        SELECT
            payment_id, person_id, project, CAST(amount AS DOUBLE) AS amount,
            CAST(pay_date AS DATE) AS pay_date, bank_account, approver
        FROM df_payments
    """)
    con.unregister("df_payments")

    con.execute("""
        CREATE VIEW benefit_payment_details AS
        SELECT bp.*, p.name, p.village, p.status, p.death_date
        FROM benefit_payments bp
        LEFT JOIN persons p USING (person_id)
    """)

    con.execute("""CREATE OR REPLACE TABLE data_dictionary AS
        SELECT * FROM (VALUES
            ('procurement_projects', '公开政府采购项目', 'id：项目编号；title：项目名称；industry：行业；province：省份；phase：采购阶段；budget_wan：预算（万元）；agency：采购单位；agent：代理机构；date：公告日期；is_it：是否信息化项目；it_type：信息化类型；is_ministry：是否部委；winner：中标单位（公开数据覆盖有限）'),
            ('persons', '合成人员信息（虚构）', 'person_id：人员编号；name：姓名（虚构）；village：村；status：生存状态；death_date：死亡日期；bank_account：银行账号（虚构）'),
            ('benefit_payments', '合成惠民补贴发放记录（虚构）', 'payment_id：发放记录号；person_id：人员编号；project：补贴项目；amount：金额（元）；pay_date：发放日期；bank_account：收款账号（虚构）；approver：审核人（虚构）'),
            ('benefit_payment_details', '合成发放记录+人员信息视图（虚构）', '在 benefit_payments 基础上增加 name、village、status、death_date')
        ) AS t(table_name, description, columns)
    """)

    print("procurement_projects:", con.execute("SELECT count(*) FROM procurement_projects").fetchone()[0])
    print("persons:", con.execute("SELECT count(*) FROM persons").fetchone()[0])
    print("benefit_payments:", con.execute("SELECT count(*) FROM benefit_payments").fetchone()[0])
    print("sample:")
    for row in con.execute("SELECT person_id, name, village, status FROM persons LIMIT 3").fetchall():
        print(" ", row)
    con.close()

    (PROC / "data_dictionary.md").write_text(
        "# 数据字典\n\n"
        "## procurement_projects（公开政府采购项目）\n"
        "- `id` 项目编号；`title` 项目名称；`industry` 行业；`province` 省份；`phase` 采购阶段\n"
        "- `budget_wan` 预算金额（万元）；`agency` 采购单位；`agent` 代理机构；`date` 公告日期\n"
        "- `is_it` 是否信息化项目；`it_type` 信息化类型；`is_ministry` 是否部委；`winner` 中标单位\n\n"
        "## benefit_payments（合成补贴发放记录）\n"
        "- `payment_id` 发放记录号；`person_id` 人员编号；`project` 补贴项目；`amount` 金额（元）；`pay_date` 发放日期；`bank_account` 银行账号；`approver` 审核人\n\n"
        "## persons（合成人员）\n"
        "- `person_id` 人员编号；`name` 姓名；`village` 村；`status` 状态（正常/死亡）；`death_date` 死亡日期；`bank_account` 银行账号\n\n"
        "## benefit_payment_details（视图）\n"
        "- benefit_payments + name、village、status、death_date\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
