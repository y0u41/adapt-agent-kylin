#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容入口：生成技术方案中的流程图（drawio 规范）。

历史版本用 matplotlib 画 2-1/2-2；自 2026-12-06 起统一改为
`docs/tech.drawio` 的 drawio 视觉规范。旧脚本已移除，避免误用旧风格。

用法：
    python scripts/make_figures.py

等价于：
    python scripts/make_flowcharts.py
    python scripts/render_drawio.py docs/初赛/技术方案/assets/fig-2-1-architecture.drawio \
        docs/初赛/技术方案/assets/fig-2-2-state-machine.drawio
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_flowcharts.py")], check=True)
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "render_drawio.py"),
            str(ROOT / "docs" / "初赛" / "技术方案" / "assets" / "fig-2-1-architecture.drawio"),
            str(ROOT / "docs" / "初赛" / "技术方案" / "assets" / "fig-2-2-state-machine.drawio"),
        ],
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
