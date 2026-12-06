#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 G3 需要带进虚拟机的文件打成一个包：artifacts/g3/g3-bundle.tar.gz

用法：
    python scripts/make_g3_bundle.py

包内结构（解到 ~/work/tools 后即可直接用）：
    adapt_agent/          工具本体（源码感知 + 环境探测 + 差异建模 + 报告）
    g3_compare.py         两次运行比对脚本
    README.txt            三步用法

只打包 .py 与 data/*.json，不带 __pycache__，保证体积小、跨机器一致。
"""

from __future__ import annotations

import hashlib
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_PKG = ROOT / "src" / "adapt_agent"
COMPARE = ROOT / "scripts" / "g3_compare.py"
OUT = ROOT / "artifacts" / "g3" / "g3-bundle.tar.gz"

README = """G3 工具包（解压到 ~/work/tools 后使用）
========================================

1) 依赖分析（跑两次，输出到两个目录）
   cd ~/work/tools
   python3 -m adapt_agent.cli analyze --src ~/work/baseline/keepassxc-2.7.4 --out ~/work/g3/run1

2) 两次运行比对
   python3 ~/work/tools/g3_compare.py --run1 ~/work/g3/run1 --run2 ~/work/g3/run2 --out ~/work/g3/compare

3) 看结论
   cat ~/work/g3/compare/compare.md

说明：工具只用 Python 标准库，不需要 pip 安装任何东西；只读探测，不改系统。
"""


def collect() -> list[tuple[Path, str]]:
    entries: list[tuple[Path, str]] = []
    for path in sorted(SRC_PKG.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        entries.append((path, path.relative_to(SRC_PKG.parent).as_posix()))
    entries.append((COMPARE, "g3_compare.py"))
    return entries


def main() -> int:
    if not COMPARE.exists():
        raise SystemExit("缺少 %s" % COMPARE)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    entries = collect()

    with tarfile.open(OUT, "w:gz") as tar:
        for path, arcname in entries:
            tar.add(str(path), arcname=arcname)
        readme = README.encode("utf-8")
        info = tarfile.TarInfo("README.txt")
        info.size = len(readme)
        info.mode = 0o644
        import io

        tar.addfile(info, io.BytesIO(readme))

    digest = hashlib.sha256(OUT.read_bytes()).hexdigest().upper()
    print("输出 : %s" % OUT)
    print("大小 : %.1f KB" % (OUT.stat().st_size / 1024))
    print("条目 : %d" % (len(entries) + 1))
    print("SHA256: %s" % digest)
    for _, arcname in entries:
        print("  - %s" % arcname)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
