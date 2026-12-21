"""初始化 / 同步法规内容主库（DuckDB）与检索索引。

幂等：首次从 regulations.jsonl 导入 DuckDB；以后以 DuckDB 为内容主库，重建 JSONL/meta。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.regulation_admin import ensure_regulation_schema, rebuild_regulation_index  # noqa: E402


def main() -> None:
    stats = ensure_regulation_schema()
    rebuilt = rebuild_regulation_index()
    print(f"法规内容库：{stats['documents']} 部 / {stats['active_articles']} 条有效法条；变更记录 {stats['changes']} 条")
    print(f"检索索引已同步：{rebuilt['documents']} 部 / {rebuilt['articles']} 条")


if __name__ == "__main__":
    main()
