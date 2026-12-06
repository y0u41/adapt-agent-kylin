#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成"演示用"知识库：删掉指定映射，用来复现 unknown 分支。

用法：
    python scripts/make_demo_kb.py --drop Minizip --out /tmp/kb-unknown.json
    python -m adapt_agent.cli analyze --src <源码> --out artifacts/demo-unknown \
        --kb /tmp/kb-unknown.json

只读原知识库，不改它；输出是一个新的 JSON。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KB = ROOT / "src" / "adapt_agent" / "data" / "deps-kb.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="构造缺映射的知识库，演示 unknown 分支")
    parser.add_argument("--drop", nargs="+", default=["Minizip"],
                        help="要删除映射的依赖名（可多个）")
    parser.add_argument("--kb", default=str(DEFAULT_KB), help="原知识库路径")
    parser.add_argument("--out", required=True, help="输出 JSON 路径")
    args = parser.parse_args()

    kb = json.loads(Path(args.kb).read_text(encoding="utf-8"))
    drop = {name.lower() for name in args.drop}
    before = len(kb.get("mappings", []))
    kb["mappings"] = [
        m for m in kb.get("mappings", [])
        if str(m.get("find_package", "")).lower() not in drop
    ]
    removed = before - len(kb["mappings"])
    kb["description"] = str(kb.get("description", "")) + " [演示副本：已删除 %d 条映射]" % removed

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(kb, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已写入: %s（删除 %d 条映射：%s）" % (out, removed, "、".join(args.drop)))
    return 0 if removed else 1


if __name__ == "__main__":
    raise SystemExit(main())
