#!/usr/bin/env python3
"""一条命令跑完提交前质量门禁。

    python scripts/check_all.py

顺序：测试 → Python 3.8 → 文档一致性 → 安全扫描 → 提交包预检。
任一失败即返回 1。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("测试", [sys.executable, "-m", "pytest", "-q"]),
    ("类型检查", [sys.executable, "-m", "mypy", "src/adapt_agent", "--ignore-missing-imports"]),
    ("Python 3.8", [sys.executable, "scripts/check_py38.py"]),
    ("文档一致性", [sys.executable, "scripts/check_docs.py"]),
    ("安全扫描", [sys.executable, "scripts/scan_repo.py"]),
    ("提交包预检", [sys.executable, "scripts/make_submit_bundle.py", "--dry-run"]),
]


def main() -> int:
    failed: list[str] = []
    for name, command in STEPS:
        print("==> %s" % name)
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode != 0:
            failed.append(name)
    print()
    if failed:
        print("未通过：%s" % "、".join(failed))
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
