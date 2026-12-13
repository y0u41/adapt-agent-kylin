#!/usr/bin/env python3
"""全仓库安全扫描：密钥、主机绝对路径、私钥。

覆盖范围：
- 文本文件（源码、文档、脚本、JSON）；
- Office 文档（.docx/.pptx/.xlsx）内部的 XML；
- 与提交包扫描共用同一组规则。

用法：
    python scripts/scan_repo.py
    python scripts/scan_repo.py --include-archive
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

try:  # 作为包导入（pytest）
    from scripts.make_submit_bundle import SECRET_PATTERNS
except ImportError:  # 作为脚本运行（python scripts/scan_repo.py）
    from make_submit_bundle import SECRET_PATTERNS

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git", ".pytest_cache", "__pycache__", "dist", "artifacts", "sources",
    "原始截图", "node_modules", ".venv", "venv",
}
TEXT_SUFFIXES = {".py", ".md", ".sh", ".json", ".jsonl", ".toml", ".txt", ".yml", ".yaml", ".ps1", ".cfg", ".ini", ".log"}
ARCHIVE_SUFFIXES = {".docx", ".pptx", ".xlsx"}


def iter_files(root: Path, include_archive: bool) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if not include_archive and rel.parts[:3] == ("docs", "初赛", "技术方案"):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES | ARCHIVE_SUFFIXES:
            continue
        if path.stat().st_size > 8 * 1024 * 1024:
            continue
        files.append(path)
    return sorted(files)


def scan_text(path: Path, root: Path) -> list[str]:
    hits: list[str] = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return hits
    for lineno, line in enumerate(text.splitlines(), 1):
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(line):
                hits.append("%s:%d  %s  %s" % (path.relative_to(root), lineno, label, line.strip()[:120]))
    return hits


def scan_office(path: Path, root: Path) -> list[str]:
    hits: list[str] = []
    try:
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.endswith(".xml")]
            for name in names:
                try:
                    text = archive.read(name).decode("utf-8", errors="ignore")
                except (KeyError, OSError):
                    continue
                for pattern, label in SECRET_PATTERNS:
                    if pattern.search(text):
                        hits.append("%s!%s  %s" % (path.relative_to(root), name, label))
                        break
    except (zipfile.BadZipFile, OSError):
        return hits
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="仓库安全扫描")
    parser.add_argument("--include-archive", action="store_true", help="连 docs/初赛/技术方案 也扫描")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    files = iter_files(root, args.include_archive)
    findings: list[str] = []
    for path in files:
        if path.suffix.lower() in ARCHIVE_SUFFIXES:
            findings.extend(scan_office(path, root))
        else:
            findings.extend(scan_text(path, root))

    for item in findings:
        print(item)
    print("扫描 %d 个文件，命中 %d 处" % (len(files), len(findings)))
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
