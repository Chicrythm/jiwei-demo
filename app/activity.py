"""轻量操作记录：用于工作台“最近操作”和演示审计感。

只记录演示环境中的操作摘要；真实生产环境应接入正式审计、权限和留存机制。
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import json

ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = ROOT / "data" / "processed" / "activity_log.jsonl"


def log_activity(module: str, action: str, status: str = "成功", detail: str = "") -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "module": module,
            "action": action,
            "status": status,
            "detail": (detail or "")[:160],
        }
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        # 日志写入失败不能阻断主业务/演示流程
        pass


def recent_activities(limit: int = 8) -> list[dict[str, Any]]:
    if not LOG_PATH.exists():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for line in LOG_PATH.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        return []
    return list(reversed(rows))
