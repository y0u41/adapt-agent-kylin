#!/usr/bin/env python3
"""文档一致性检查。

1. 文档里引用的仓库路径是否存在；
2. 版本号是否三处一致（`__init__.py`、`pyproject.toml`、README）；
3. README 与 STATUS 是否含当前事实数字、是否残留旧版本数字。

用法：
    python scripts/check_docs.py
"""

from __future__ import annotations

import argparse
import json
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
    "docs/STATUS.md",
    "docs/PRD.md",
    "docs/Tech_Design.md",
    "docs/AGENTS.md",
    "docs/Build.md",
    "docs/decisions.md",
    "docs/初赛/ONE_PAGER.md",
    "docs/复赛/执行卡.md",
    "docs/复赛/复赛重建执行卡.md",
    "docs/复赛/提交清单.md",
    "docs/重建/环境配置指南.md",
    "docs/plans/复赛M1.md",
    "docs/plans/复赛M2.md",
    "docs/plans/复赛M3.md",
    "docs/plans/复赛M4.md",
    "docs/plans/项目自检与优化.md",
    "docs/plans/复赛提分.md",
    "docs/plans/代码精修.md",
    "docs/重建/快照与素材管理.md",
    "docs/重建/执行手册.md",
    "docs/重建/重建全流程.md",
    "docs/plans/决赛预研.md",
    "docs/复赛/适配报告.md",
    "docs/复赛/统一镜像自测.md",
    "docs/复赛/答辩PPT.md",
    "docs/runs/README.md",
    "docs/runs/2026-12-09-clean-ab/README.md",
    "docs/runs/2026-12-08-m2/README.md",
]
PREFIXES = ("docs/", "scripts/", "skill/", "tests/", "src/adapt_agent/")
RUNTIME_GENERATED = {"skill/install-report.json"}
# 当前事实来自 `docs/facts.json`（由 STATUS 与发布轮证据核对后维护）。
# 不再把 v0.3 的数字写死成"必须出现"，否则改对文档反而会失败。
FACTS_FILE = ROOT / "docs" / "facts.json"
CURRENT_DOCS = ("README.md", "docs/STATUS.md")
# 评委直接打开的材料。历史审计和阶段计划不在此列。
JUDGE_DOCS = (
    "docs/PRD.md",
    "docs/复赛/适配报告.md",
    "docs/复赛/评分点映射.md",
    "docs/复赛/统一镜像自测.md",
    "docs/复赛/答辩PPT.md",
    "docs/releases/v0.4.0.md",
    "SECURITY.md",
)
JUDGE_FORBIDDEN = ("251 测试", "legacy 保留回退", "legacy 保留", "初赛 MVP")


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
    """当前文档必须含现状数字、不得残留旧版本的数字；不通过会让检查失败。"""
    if not FACTS_FILE.is_file():
        return ["缺少 docs/facts.json，无法核对当前数字"]
    facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    required = [
        facts["tool_version"],
        facts["manifest_hash_prefix"],
        facts["deb_size"],
        facts["core_profile"],
        facts["gui_profile"],
        facts["adapters"],
        facts["release_matrix"],
    ]
    problems: list[str] = []
    for rel in CURRENT_DOCS:
        path = root / rel
        if not path.exists():
            problems.append("%s 不存在，无法核对数字" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        for token in required:
            if token not in text:
                problems.append("%s 缺少当前数字：%s" % (rel, token))
        if path.name == "README.md":
            for stale in facts.get("forbidden_in_current_docs", []):
                if stale in text:
                    problems.append("%s 仍含过期数字：%s" % (rel, stale))
    return problems


def check_judge_wording(root: Path) -> list[str]:
    """评委材料里的当前表述不能再写已退出的架构或过期测试数。"""
    problems: list[str] = []
    for rel in JUDGE_DOCS:
        path = root / rel
        if not path.is_file():
            problems.append("%s 不存在，无法核对该材料口径" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        for token in JUDGE_FORBIDDEN:
            if token in text:
                problems.append("%s 仍含过期口径：%s" % (rel, token))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="文档一致性检查")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    path_problems = check_paths(root)
    version_problems = check_version(root)
    number_problems = check_numbers(root)
    wording_problems = check_judge_wording(root)

    if path_problems:
        print("引用路径不存在：")
        for item in path_problems:
            print("  - " + item)
    if version_problems:
        print("版本问题：")
        for item in version_problems:
            print("  - " + item)
    if number_problems:
        print("数字与事实不一致：")
        for item in number_problems:
            print("  - " + item)
    if wording_problems:
        print("评委材料口径过期：")
        for item in wording_problems:
            print("  - " + item)

    failed = path_problems or version_problems or number_problems or wording_problems
    if not failed:
        print("文档检查通过")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
