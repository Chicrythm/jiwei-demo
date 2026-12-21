"""新表接入模拟：vehicle_usage.csv → 质检 → DuckDB → 数据目录 → 语义扩展 → 验收查询。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import yaml

from .activity import log_activity
from .catalog import upsert_dataset

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "raw" / "synthetic" / "vehicle_usage.csv"
DB_PATH = ROOT / "data" / "processed" / "jiwei_demo.duckdb"
EXT_PATH = ROOT / "data" / "semantic" / "extensions" / "vehicle_usage.yaml"
DICT_PATH = ROOT / "data" / "processed" / "data_dictionary.md"

REQUIRED = ["record_id", "vehicle_id", "plate_no", "use_date", "start_time", "end_time", "purpose", "destination", "mileage", "driver", "approver", "is_weekend"]

EXTENSION_YAML = """version: 1
domains:
  vehicle:
    label: 公务用车（合成数据，模拟接入）
    table: vehicle_usage
    description: 模拟接入的公车使用记录；record_id 唯一；is_weekend 为周末布尔标识。
    metrics:
      trip_count:
        label: 用车次数
        expr: "COUNT(*)"
        type: integer
      mileage_total_km:
        label: 行驶里程合计（公里）
        expr: "ROUND(SUM(mileage), 1)"
        type: number
      avg_mileage_km:
        label: 平均单次里程（公里）
        expr: "ROUND(AVG(mileage), 1)"
        type: number
      weekend_trip_count:
        label: 周末用车次数
        expr: "COUNT(*) FILTER (WHERE is_weekend)"
        type: integer
    dimensions:
      vehicle_id:
        label: 车辆编号
        expr: "vehicle_id"
        type: string
      purpose:
        label: 用车用途
        expr: "purpose"
        type: string
      month:
        label: 月份
        expr: "strftime('%Y-%m', use_date)"
        type: string
    filters:
      vehicle_id:
        label: 车辆编号
        expr: "vehicle_id"
        type: string
      purpose:
        label: 用车用途
        expr: "purpose"
        type: string
      month:
        label: 月份
        expr: "strftime('%Y-%m', use_date)"
        type: string
"""


def _read_csv() -> pd.DataFrame:
    df = pd.read_csv(
        CSV_PATH,
        dtype={**{c: str for c in REQUIRED if c not in ("mileage", "is_weekend", "use_date")}},
    )
    df["mileage"] = pd.to_numeric(df["mileage"], errors="coerce")
    df["is_weekend"] = df["is_weekend"].astype(str).str.lower().isin(["true", "1", "yes"])
    df["use_date_parsed"] = pd.to_datetime(df["use_date"], errors="coerce")
    return df


def profile_vehicle_usage() -> tuple[pd.DataFrame, dict[str, Any], list[tuple[str, bool, str]]]:
    """返回 (数据帧, 指标, 质检项)。质检项为 (名称, 是否通过, 说明)。"""
    df = _read_csv()
    checks: list[tuple[str, bool, str]] = []
    missing_cols = [c for c in REQUIRED if c not in df.columns]
    checks.append(("字段完整性", not missing_cols, "缺少字段：" + "、".join(missing_cols) if missing_cols else "12 个字段齐全"))
    key_null = int(df[["record_id", "vehicle_id", "use_date"]].isna().any(axis=1).sum())
    checks.append(("关键字段非空", key_null == 0, f"关键字段缺失行：{key_null}"))
    dup = int(df["record_id"].duplicated().sum())
    checks.append(("主键唯一（record_id）", dup == 0, f"重复记录：{dup}"))
    bad_dates = int(df["use_date_parsed"].isna().sum())
    checks.append(("日期可解析", bad_dates == 0, f"无法解析日期的行：{bad_dates}"))
    bad_mileage = int((df["mileage"].isna() | (df["mileage"] < 0)).sum())
    checks.append(("里程数值", bad_mileage == 0, f"异常里程行：{bad_mileage}"))
    valid_dates = df["use_date_parsed"].dropna()
    date_range = ""
    if not valid_dates.empty:
        date_range = f"{valid_dates.min().date()} 至 {valid_dates.max().date()}"
    metrics = {
        "rows": int(len(df)),
        "columns": int(len(df.columns) - 1),  # exclude helper use_date_parsed
        "empty_cells": int(df.drop(columns=["use_date_parsed"]).isna().sum().sum()),
        "date_range": date_range,
        "vehicles": int(df["vehicle_id"].nunique()),
        "weekend_records": int(df["is_weekend"].sum()),
        "duplicate_records": dup,
    }
    return df, metrics, checks


def vehicle_table_exists() -> bool:
    if not DB_PATH.exists():
        return False
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'vehicle_usage'").fetchone()[0] > 0
    except Exception:
        return False
    finally:
        con.close()


def vehicle_validation() -> pd.DataFrame:
    """接入后的验收查询（只读）。"""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute("""
            SELECT purpose AS "用车用途",
                   COUNT(*) AS "用车次数",
                   ROUND(SUM(mileage), 1) AS "行驶里程合计（公里）"
            FROM vehicle_usage
            GROUP BY purpose
            ORDER BY "用车次数" DESC
        """).fetchdf()
    finally:
        con.close()


def ingest_vehicle_usage() -> dict[str, Any]:
    """执行模拟接入（可重复执行）。"""
    df, metrics, checks = profile_vehicle_usage()
    if any(not ok for _, ok, _ in checks):
        log_activity("数据资产", "模拟接入公车使用记录", "失败", "质检未通过")
        raise ValueError("质检未通过：" + "；".join(f"{name}（{msg}）" for name, ok, msg in checks if not ok))

    typed = df.drop(columns=["use_date_parsed"]).copy()
    typed["use_date"] = df["use_date_parsed"].dt.date
    typed["is_weekend"] = typed["is_weekend"].astype(bool)
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("DROP TABLE IF EXISTS vehicle_usage")
        con.register("df_vehicle", typed)
        con.execute("""
            CREATE TABLE vehicle_usage AS
            SELECT
                record_id, vehicle_id, plate_no, CAST(use_date AS DATE) AS use_date,
                start_time, end_time, purpose, destination,
                CAST(mileage AS DOUBLE) AS mileage, driver, approver,
                CAST(is_weekend AS BOOLEAN) AS is_weekend
            FROM df_vehicle
        """)
        con.unregister("df_vehicle")
    finally:
        con.close()

    EXT_PATH.parent.mkdir(parents=True, exist_ok=True)
    EXT_PATH.write_text(EXTENSION_YAML, encoding="utf-8")

    quality = (
        f"12 个字段；{metrics['rows']} 条；record_id 唯一；"
        f"日期 {metrics['date_range']}；{metrics['vehicles']} 辆车；周末记录 {metrics['weekend_records']} 条"
    )
    upsert_dataset({
        "id": "vehicle_usage",
        "name": "公务用车使用记录（合成）",
        "kind": "合成数据",
        "source": "模拟接入 CSV（程序生成，虚构）",
        "records": metrics["rows"],
        "unit": "条",
        "sensitivity": "合成/演示",
        "status": "已接入",
        "owner": "演示数据组",
        "updated_at": "2026-12-18",
        "quality": quality,
        "fields": [c for c in REQUIRED],
        "use": "新表接入演示、语义问数（vehicle 领域）",
    })

    # 追加数据字典（幂等：有标记则不重复追加）
    marker = "## vehicle_usage（模拟接入）"
    if DICT_PATH.exists() and marker not in DICT_PATH.read_text(encoding="utf-8"):
        with DICT_PATH.open("a", encoding="utf-8") as f:
            f.write(
                "\n" + marker + "\n"
                "- `record_id` 记录号（唯一）；`vehicle_id` 车辆编号；`plate_no` 车牌（虚构）；`use_date` 用车日期\n"
                "- `start_time` 开始时间；`end_time` 结束时间；`purpose` 用途；`destination` 目的地\n"
                "- `mileage` 里程（公里）；`driver` 驾驶员（虚构）；`approver` 审批人（虚构）；`is_weekend` 是否周末\n"
            )

    log_activity("数据资产", "模拟接入公车使用记录", "成功", f"{metrics['rows']} 条；已写入 DuckDB、数据目录与语义扩展")

    return {"metrics": metrics, "checks": checks, "validation": vehicle_validation(), "catalog_id": "vehicle_usage"}
