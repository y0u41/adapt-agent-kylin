#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把复赛 M1 工具打成一个包：artifacts/adapt/adapt-bundle.tar.gz

用法：
    python scripts/make_adapt_bundle.py

包内结构（解到 ~/work/adapt-tools 后即可用）：
    adapt_agent/     工具本体（标准库，无第三方依赖）
    run.sh           一键入口
    pyproject.toml   项目元数据
    README.txt       VM 上三步用法
"""

from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_PKG = ROOT / "src" / "adapt_agent"
OUT = ROOT / "artifacts" / "adapt" / "adapt-bundle.tar.gz"

README = """复赛 M1 工具包（解压到 ~/work/adapt-tools 后使用）
====================================================

0) 依赖（只需一次）
   sudo apt install -y build-essential cmake ninja-build pkg-config dpkg-dev desktop-file-utils

1) 解压
   mkdir -p ~/work/adapt-tools
   tar xzf adapt-bundle.tar.gz -C ~/work/adapt-tools

2) 干跑（只分析 + 计划，不编译）
   cd ~/work/adapt-tools
   bash run.sh --src ~/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt-dry --adapt --dry-run --yes

3) 全链路（先 minimal，证明链路通）
   bash run.sh --src ~/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt-min --adapt --yes \
       --feature-mode minimal --jobs 2 --fresh

4) 全特性（对齐官方安装包，时间更长）
   bash run.sh --src ~/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt-full --adapt --yes \
       --feature-mode full --jobs 2 --fresh

产物：
   <out>/report.md            8 章适配报告
   <out>/dist/*.deb           安装包
   <out>/software-profile.json 软件画像
   <out>/logs/                过程日志
   <out>/decision-log.jsonl   决策五元组

说明：工具只依赖 Python 3 标准库；打包/依赖求解调用系统的 dpkg-deb / dpkg-shlibdeps。
"""


def collect() -> list[tuple[Path, str]]:
    entries: list[tuple[Path, str]] = []
    for path in sorted(SRC_PKG.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        entries.append((path, path.relative_to(SRC_PKG.parent).as_posix()))
    for extra in ("run.sh", "pyproject.toml"):
        path = ROOT / extra
        if path.exists():
            entries.append((path, extra))
    return entries


def main() -> int:
    if not SRC_PKG.exists():
        raise SystemExit("缺少 %s" % SRC_PKG)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    entries = collect()
    with tarfile.open(OUT, "w:gz") as tar:
        for path, arcname in entries:
            tar.add(str(path), arcname=arcname)
        data = README.encode("utf-8")
        info = tarfile.TarInfo("README.txt")
        info.size = len(data)
        info.mode = 0o644
        tar.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest().upper()
    print("输出 : %s" % OUT)
    print("大小 : %.1f KB" % (OUT.stat().st_size / 1024))
    print("条目 : %d" % (len(entries) + 1))
    print("SHA256: %s" % digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
