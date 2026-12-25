#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把复赛工具打成一个包：artifacts/adapt/adapt-bundle.tar.gz

用法：
    python scripts/make_adapt_bundle.py

包内结构（解到 ~/work/adapt-tools 后即可用）：
    adapt_agent/     工具本体（标准库，无第三方依赖）
    run.sh           一键入口
    pyproject.toml   项目元数据
    skill/           智能体 Skill 定义
    scripts/         安装、受控场景、矩阵等辅助脚本
    README.txt       VM 上录制/复现步骤（0.4.0 口径）
"""

from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_PKG = ROOT / "src" / "adapt_agent"
OUT = ROOT / "artifacts" / "adapt" / "adapt-bundle.tar.gz"

README = """复赛工具包 adapt-agent 0.4.0（解压到 ~/work/adapt-tools 后使用）
============================================================

0) 解压
   mkdir -p ~/work/adapt-tools
   tar xzf adapt-bundle.tar.gz -C ~/work/adapt-tools
   cd ~/work/adapt-tools
   bash run.sh --version        # 期望 adapt-agent 0.4.0，构建系统 4 项

1) 源码（10-clean 快照已带源码，可跳过）
   mkdir -p /data/work/baseline
   tar xf keepassxc-2.7.4.tar.gz -C /data/work/baseline
   test -f /data/work/baseline/keepassxc-2.7.4/CMakeLists.txt && echo OK

2) 环境门禁（不通过就不允许编译）
   bash run.sh bootstrap \
     --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/bootstrap \
     --profile full
   通过判据：bootstrap.json 中 "ready": true，env-manifest 哈希前 8 位 38f355ea
   注意：不要加 --archive（archive 路径与 sha256 会进入 manifest_hash）

3) 一键全链路（推荐）
   bash run.sh all \
     --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/full --yes \
     --feature-mode full --jobs 2 --install-deb
   等价分步：
   bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/full --adapt --yes \
     --feature-mode full --jobs 2 --fresh --install-deb \
     --manifest /data/work/adapt/bootstrap/env-manifest.json

4) 验收
   python3 -c "import json; p='/data/work/adapt/full/'; s=json.load(open(p+'state.json')); v=json.load(open(p+'verify.json')); pr=json.load(open(p+'software-profile.json')); c=pr['completeness_v2']; print(s['status'], v['install_ok'], v['version_output'], v['ldd_missing'], c['core'], c['gui'])"
   ls -lh /data/work/adapt/full/dist/*.deb
   grep -c '^## ' /data/work/adapt/full/report.md

产物：
   <out>/report.md             8 章适配报告
   <out>/dist/*.deb            安装包
   <out>/software-profile.json 软件画像（核心 10 + GUI 5）
   <out>/verify.json           安装/desktop/ldd 验证
   <out>/logs/                 过程日志（含 package-deps.log）
   <out>/decision-log.jsonl    决策五元组

说明：
- 工具只依赖 Python 3 标准库；打包/依赖求解调用系统 dpkg-deb / dpkg-shlibdeps；
- 模型默认关闭（ADAPT_LLM=off），发布轮 0 次调用；受控场景真实调用需：
  ADAPT_LLM=on、ADAPT_LLM_PROVIDER、ADAPT_LLM_BASE_URL、ADAPT_LLM_MODEL、ADAPT_LLM_API_KEY
  （先用 python3 scripts/check_llm.py 自检；密钥只放环境变量或本地 adapt.env，不进仓库/提交包）；
- 本地配置文件（可选，不进 bundle / 提交包）：把上述 export 行写到
  ~/work/adapt-tools/adapt.env（chmod 600）或 ~/.config/adapt-agent/env，
  run.sh / check_llm.py / run_m2_scenarios.sh 自动读取；已有环境变量优先；
  也可用 ADAPT_ENV_FILE 指定路径；
- Skill 安装：python3 scripts/install_skill.py --check / --install；
- 完整复赛环境与验收步骤见 docs/重建/执行手册.md。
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
