"""生成用于“新表接入模拟”的合成公务用车使用记录。"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "synthetic" / "vehicle_usage.csv"
OUT.parent.mkdir(parents=True, exist_ok=True)
rng = random.Random(20261218)

VEHICLES = [f"公车-{i:02d}" for i in range(1, 9)]
PLATES = [f"示A·{70001 + i}" for i in range(8)]
DRIVERS = ["王强", "李敏", "周涛", "陈丽", "赵磊", "孙建国", "刘芳"]
APPROVERS = ["王强", "李敏", "周涛", "陈丽", "赵磊"]
PURPOSES = ["公务出行", "会议保障", "应急用车", "调研用车", "其他"]
DESTINATIONS = ["市纪委监委", "市委党校", "市会议中心", "某县调研点", "高铁站", "机场", "其他"]
START = date(2026, 9, 1)
END = date(2026, 11, 30)
DAYS = (END - START).days + 1


def main() -> None:
    rows = []
    for i in range(1, 181):
        d = START + timedelta(days=rng.randrange(DAYS))
        sh = rng.choice([8, 9, 10, 13, 14, 15, 18])
        sm = rng.choice([0, 10, 20, 30, 40, 50])
        duration = rng.choice([30, 45, 60, 90, 120, 180, 240])
        start_minutes = sh * 60 + sm
        end_minutes = start_minutes + duration
        if end_minutes > 23 * 60 + 30:
            end_minutes = 23 * 60 + 30
        v = rng.randrange(8)
        rows.append({
            "record_id": f"VU2026-{i:04d}",
            "vehicle_id": VEHICLES[v],
            "plate_no": PLATES[v],
            "use_date": d.isoformat(),
            "start_time": f"{start_minutes // 60:02d}:{start_minutes % 60:02d}",
            "end_time": f"{end_minutes // 60:02d}:{end_minutes % 60:02d}",
            "purpose": rng.choice(PURPOSES),
            "destination": rng.choice(DESTINATIONS),
            "mileage": round(rng.uniform(6, 140), 1),
            "driver": rng.choice(DRIVERS),
            "approver": rng.choice(APPROVERS),
            "is_weekend": d.weekday() >= 5,
        })
    fields = ["record_id", "vehicle_id", "plate_no", "use_date", "start_time", "end_time", "purpose", "destination", "mileage", "driver", "approver", "is_weekend"]
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
