"""数据资产目录（data/catalog/datasets.json）的读写。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "datasets.json"


def load_catalog() -> dict[str, Any]:
    if not CATALOG_PATH.exists():
        return {"updated_at": "", "datasets": []}
    try:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        if "datasets" not in data:
            data["datasets"] = []
        return data
    except Exception:
        return {"updated_at": "", "datasets": []}


def save_catalog(data: dict[str, Any]) -> None:
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def upsert_dataset(entry: dict[str, Any], updated_at: str | None = None) -> None:
    data = load_catalog()
    updated_at = updated_at or datetime.now().strftime("%Y-%m-%d")
    datasets = [d for d in data.get("datasets", []) if d.get("id") != entry.get("id")]
    datasets.append(entry)
    data["datasets"] = datasets
    data["updated_at"] = updated_at
    save_catalog(data)


def get_dataset(dataset_id: str) -> dict[str, Any] | None:
    for d in load_catalog().get("datasets", []):
        if d.get("id") == dataset_id:
            return d
    return None
