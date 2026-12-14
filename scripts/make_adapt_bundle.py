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

README = """复赛工具包（解压到 ~/work/adapt-tools 后使用）
=================================================

0) 解压
   mkdir -p ~/work/adapt-tools
   tar xzf adapt-bundle.tar.gz -C ~/work/adapt-tools
   cd ~/work/adapt-tools

1) 放源码
   mkdir -p /data/work/baseline
   tar xf keepassxc-2.7.4.tar.gz -C /data/work/baseline
   test -f /data/work/baseline/keepassxc-2.7.4/CMakeLists.txt && echo OK

2) 环境准备（硬门禁；不通过就不允许编译）
   bash run.sh bootstrap \
     --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/bootstrap \
     --profile full \
     --archive /data/work/baseline/keepassxc-2.7.4.tar.gz
   通过判据：bootstrap.json 中 "ready": true

   可选：只检查不装包
   bash run.sh bootstrap ... --check-only

   可选：复核环境
   bash run.sh verify-env \
     --manifest /data/work/adapt/bootstrap/env-manifest.json --profile full

3) 干跑（只分析 + 计划，不编译）
   bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt/dry --adapt --dry-run --yes

4) 全链路 minimal（先证明链路通）
   bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt/min --adapt --yes \
       --feature-mode minimal --jobs 2 --fresh --install-deb

5) 全特性 full（对齐官方安装包，时间更长）
   bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
       --out /data/work/adapt/full --adapt --yes \
       --feature-mode full --jobs 2 --fresh --install-deb

6) 五项目发布矩阵（需源码在 /data/work/baseline，sudo 免密）
   bash scripts/final_matrix.sh --jobs 2
   产物：/data/work/adapt/release/ 与 ~/桌面/release-evidence.tar.gz

产物：
   <out>/report.md             8 章适配报告
   <out>/dist/*.deb            安装包
   <out>/software-profile.json 软件画像（核心 + GUI 分组计分）
   <out>/verify.json           安装/desktop/ldd 验证
   <out>/logs/                 过程日志（含 package-deps.log）
   <out>/decision-log.jsonl    决策五元组

说明：
- 工具只依赖 Python 3 标准库；打包/依赖求解调用系统 dpkg-deb / dpkg-shlibdeps；
- adapt 默认读取 <out>/../bootstrap/env-manifest.json，门禁不通过会拒绝构建；
- 调试时才用 --allow-unverified 跳过门禁；
- Skill 安装：python3 scripts/install_skill.py --check / --install。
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
    skill_dir = ROOT / "skill"
    if skill_dir.exists():
        for path in sorted(skill_dir.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                entries.append((path, path.relative_to(ROOT).as_posix()))
    for extra_script in (
        "scripts/install_skill.py",
        "scripts/check_llm_audit.py",
        "scripts/check_llm.py",
        "scripts/make_scenario_env.py",
        "scripts/summarize_run.py",
        "scripts/summarize_analysis.py",
        "scripts/selftest.py",
        "scripts/run_m2_scenarios.sh",
        "scripts/final_matrix.sh",
        "scripts/matrix_row.py",
    ):
        path = ROOT / extra_script
        if path.exists():
            entries.append((path, extra_script))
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
