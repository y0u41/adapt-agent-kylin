#!/usr/bin/env python3
"""把 skill/ 安装到常见的 Agent skill 目录。

用法：
    python scripts/install_skill.py --check
    python scripts/install_skill.py --install
    python scripts/install_skill.py --install --force
    python scripts/install_skill.py --install --repo <仓库> --home <home>

默认只检查；--install 才复制。已存在文件默认不覆盖。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skill"


def targets(repo: Path, home: Path) -> list[tuple[str, Path]]:
    return [
        ("project-opencode", repo / ".opencode" / "skills" / "adapt-agent"),
        ("project-claude", repo / ".claude" / "skills" / "adapt-agent"),
        ("project-generic", repo / "skills" / "adapt-agent"),
        ("user-opencode", home / ".config" / "opencode" / "skills" / "adapt-agent"),
        ("user-claude", home / ".claude" / "skills" / "adapt-agent"),
        ("user-codex", home / ".codex" / "skills" / "adapt-agent"),
    ]


def _copy_tree(src: Path, dest: Path, force: bool) -> list[str]:
    copied: list[str] = []
    for path in sorted(src.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(src)
        target = dest / rel
        if target.exists() and not force:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied.append(str(rel).replace("\\", "/"))
    return copied


def install(repo: Path, home: Path, force: bool, only: str | None = None) -> list[dict]:
    results: list[dict] = []
    for name, dest in targets(repo, home):
        if only and name != only:
            continue
        status = "present" if (dest / "SKILL.md").exists() else "missing"
        copied = _copy_tree(SKILL_DIR, dest, force) if not only or only == name else []
        if copied:
            status = "updated" if status == "present" and force else "installed"
        results.append({"target": name, "path": str(dest), "status": status, "copied": copied})
    return results


def check(repo: Path, home: Path, only: str | None = None) -> list[dict]:
    results: list[dict] = []
    for name, dest in targets(repo, home):
        if only and name != only:
            continue
        results.append(
            {
                "target": name,
                "path": str(dest),
                "status": "present" if (dest / "SKILL.md").exists() else "missing",
            }
        )
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="安装 adapt-agent Skill 到常见目录")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="只列出目标（默认）")
    mode.add_argument("--install", action="store_true", help="复制到目标目录")
    parser.add_argument("--force", action="store_true", help="覆盖已存在文件")
    parser.add_argument("--repo", default=str(ROOT), help="仓库根目录")
    parser.add_argument("--home", default=str(Path.home()), help="用户 home 目录")
    parser.add_argument("--target", help="只处理一个目标名")
    parser.add_argument("--report", default=str(SKILL_DIR / "install-report.json"))
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    home = Path(args.home).resolve()
    if not (SKILL_DIR / "SKILL.md").exists():
        print("缺少 skill/SKILL.md", file=sys.stderr)
        return 2

    results = install(repo, home, args.force, args.target) if args.install else check(repo, home, args.target)
    for item in results:
        print("%-18s %-9s %s" % (item["target"], item["status"], item["path"]))

    if args.install:
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(
            json.dumps({"repo": str(repo), "home": str(home), "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
