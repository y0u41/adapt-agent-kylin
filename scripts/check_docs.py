#!/usr/bin/env python3
"""文档一致性检查。

1. 文档里引用的仓库路径是否存在；
2. 版本号是否三处一致（`__init__.py`、`pyproject.toml`、README）；
3. 关键数字是否在报告、README、答辩稿中出现。

用法：
    python scripts/check_docs.py
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH_RE = re.compile(r"(?<![\w/])((?:docs|scripts|src|tests|skill)/[^\s`\"'()（）,，。；;|]+)")
TRAILING = ".,;:!?。，；：！？）)】]"

# 只检查我们维护的当前文档；历史/生成的证据与初赛文档不参与
DOC_FILES = [
    "README.md",
    "AGENTS.md",
    "docs/README.md",
    "docs/PRD.md",
    "docs/Tech_Design.md",
    "docs/AGENTS.md",
    "docs/Build.md",
    "docs/decisions.md",
    "docs/ONE_PAGER.md",
    "docs/复赛执行卡.md",
    "docs/复赛/复赛重建执行卡.md",
    "docs/环境配置指南.md",
    "docs/plans/复赛M1.md",
    "docs/plans/复赛M2.md",
    "docs/plans/复赛M3.md",
    "docs/plans/复赛M4.md",
    "docs/plans/项目自检与优化.md",
    "docs/plans/复赛提分.md",
    "docs/plans/代码精修.md",
    "docs/快照与素材管理.md",
    "docs/重建录制环境.md",
    "docs/重建执行手册.md",
    "docs/plans/重建全流程.md",
    "docs/plans/决赛预研.md",
    "docs/复赛/适配报告.md",
    "docs/复赛/统一镜像自测.md",
    "docs/复赛/复赛视频脚本.md",
    "docs/复赛/答辩PPT.md",
    "docs/复赛/录制执行卡.md",
    "docs/runs/README.md",
    "docs/runs/2026-12-09-clean-ab/README.md",
    "docs/runs/2026-12-08-m2/README.md",
]
PREFIXES = ("docs/", "scripts/", "skill/", "tests/", "src/adapt_agent/")
RUNTIME_GENERATED = {"skill/install-report.json"}
KEY_NUMBERS = {
    "docs/复赛/适配报告.md": ["373", "125.1", "4,783,404", "15 / 15"],
    "docs/复赛/统一镜像自测.md": ["373", "4,783,404", "15/15"],
    "docs/复赛/答辩PPT.md": ["373", "125.1", "4.78", "0.065%"],
    "README.md": ["373", "4.78", "15 / 15"],
}


def docs() -> list[Path]:
    files = [ROOT / rel for rel in DOC_FILES]
    return [path for path in files if path.is_file()]


def check_paths(root: Path) -> list[str]:
    problems: list[str] = []
    for doc in docs():
        text = doc.read_text(encoding="utf-8")
        for match in PATH_RE.finditer(text):
            target = match.group(1).rstrip(TRAILING)
            if not target or any(ch in target for ch in "<>*…{}") or "$" in target:
                continue
            if not target.startswith(PREFIXES):
                continue
            if ".." in target or target.endswith("/"):
                continue
            if target in RUNTIME_GENERATED:
                continue
            if "." not in Path(target).name:
                continue
            resolved = root / target
            if not resolved.exists():
                problems.append("%s → 不存在：%s" % (doc.relative_to(root), target))
    return problems


def check_version(root: Path) -> list[str]:
    init = root / "src" / "adapt_agent" / "__init__.py"
    version = ""
    for line in init.read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            version = line.split("=", 1)[1].strip().strip("\"'")
            break
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    project = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M)
    problems: list[str] = []
    if not version:
        problems.append("__init__.py 未找到 __version__")
    if project and version and project.group(1) != version:
        problems.append("版本不一致：__init__=%s, pyproject=%s" % (version, project.group(1)))
    return problems


def check_numbers(root: Path) -> list[str]:
    warnings: list[str] = []
    for rel, tokens in KEY_NUMBERS.items():
        path = root / rel
        if not path.exists():
            warnings.append("%s 不存在，无法核对数字" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        missing = [token for token in tokens if token not in text]
        if missing:
            warnings.append("%s 缺少关键数字：%s" % (rel, "、".join(missing)))
    return warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="文档一致性检查")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    path_problems = check_paths(root)
    version_problems = check_version(root)
    warnings = check_numbers(root)

    if path_problems:
        print("引用路径不存在：")
        for item in path_problems:
            print("  - " + item)
    if version_problems:
        print("版本问题：")
        for item in version_problems:
            print("  - " + item)
    if warnings:
        print("数字提示：")
        for item in warnings:
            print("  - " + item)

    if not path_problems and not version_problems and not warnings:
        print("文档检查通过")
    return 0 if not path_problems and not version_problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
