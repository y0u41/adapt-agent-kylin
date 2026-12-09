#!/usr/bin/env python3
"""全仓库安全扫描：密钥、主机绝对路径、私钥。

与提交包扫描共用同一组规则，但覆盖整个仓库（排除产物、缓存、二进制）。

用法：
    python scripts/scan_repo.py
    python scripts/scan_repo.py --include-artifacts
"""

from __future__ import annotations

import argparse
from pathlib import Path

from make_submit_bundle import SECRET_PATTERNS

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git", ".pytest_cache", "__pycache__", "dist", "artifacts", "sources",
    "图片", "node_modules", ".venv", "venv",
}
TEXT_SUFFIXES = {".py", ".md", ".sh", ".json", ".jsonl", ".toml", ".txt", ".yml", ".yaml", ".ps1", ".cfg", ".ini"}


def iter_files(root: Path, include_artifacts: bool) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if not include_artifacts and rel.parts[:2] == ("docs", "方案"):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if path.stat().st_size > 1024 * 1024:
            continue
        files.append(path)
    return sorted(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="仓库安全扫描")
    parser.add_argument("--include-artifacts", action="store_true")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    files = iter_files(root, args.include_artifacts)
    findings = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in SECRET_PATTERNS:
                if pattern.search(line):
                    findings += 1
                    print("%s:%d  %s  %s" % (path.relative_to(root), lineno, label, line.strip()[:120]))
    print("扫描 %d 个文件，命中 %d 处" % (len(files), findings))
    return 0 if findings == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
