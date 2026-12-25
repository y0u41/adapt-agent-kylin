#!/usr/bin/env python3
"""按白名单打提交包：复制 → 体积检查 → 敏感信息扫描 → 压缩。

用法：
    python scripts/make_submit_bundle.py            # 输出到 dist/adapt-agent-submit.zip
    python scripts/make_submit_bundle.py --out dist/submit --name adapt-agent
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from datetime import datetime
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 白名单：只收明确列出的文件与目录
WHITELIST_FILES = [
    "README.md",
    "run.sh",
    "pyproject.toml",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE",
    "CITATION.cff",
    "docs/PRD.md",
    "docs/README.md",
    "docs/STATUS.md",
    "docs/Tech_Design.md",
    "docs/AGENTS.md",
    "docs/Build.md",
    "docs/decisions.md",
    "docs/初赛/README.md",
    "docs/重建/环境配置指南.md",
    "docs/重建/执行手册.md",
    "docs/plans/复赛计划.md",
    "docs/plans/通用化与决赛.md",
    "docs/plans/文档整理记录.md",
    "docs/plans/全面文档整合.md",
    "docs/runs/README.md",
    "docs/runs/eval-metrics.md",
    "docs/runs/eval-metrics-v04.md",
    "docs/releases/v0.4.0.md",
]

WHITELIST_DIRS = [
    "src",
    "skill",
    "scripts",
    "tests",
    "docs/复赛",
    "docs/runs/2026-12-09-clean-ab",
    "docs/runs/2026-12-08-m2",
    "docs/runs/2026-12-10-rebuild",
    "docs/runs/2026-12-11-jq",
    "docs/runs/2026-12-11-libmpdclient",
    "docs/runs/2026-12-11-lz4",
    "docs/runs/2026-12-11-zlib",
    "docs/runs/2026-12-12-keepassxc-v04",
    "docs/runs/2026-12-12-engine-parity",
    "docs/runs/2026-12-12-escalate",
    "docs/runs/2026-12-14-release",
]

# 目录内仍需排除的文件
EXCLUDE_PATTERNS = [
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".pytest_cache",
    "*.tar.gz",
    "*.zip",
    "*.deb",
    "*.docx",
    "*.pptx",
    "*.mkv",
    "*.mp4",
    ".DS_Store",
    "Thumbs.db",
    ".env",
    "adapt.env",
    ".env.*",
]

# 本地模型配置永远不能进入提交包（即使有人把它移进了白名单目录）
NEVER_PACKAGE_NAMES = {"adapt.env", ".env"}

SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "疑似 API key（sk- 前缀）"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]{20,}"), "疑似 Bearer token"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "疑似 AWS Access Key"),
    (re.compile(r"[A-Za-z]:[\\/]{1,2}Users[\\/]", re.IGNORECASE), "主机绝对路径（盘符 + Users）"),
    (re.compile(r"[A-Za-z]:[\\/]{1,2}基于AI智能体"), "主机工作目录绝对路径"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "私钥"),
]

MAX_BYTES = 10 * 1024 * 1024


def _is_excluded(rel: Path) -> bool:
    parts = rel.parts
    if any(part in {"__pycache__", ".pytest_cache", ".git"} for part in parts):
        return True
    if rel.name in NEVER_PACKAGE_NAMES:
        return True
    return any(fnmatch(rel.name, pattern) for pattern in EXCLUDE_PATTERNS)


def _iter_dir(base: Path, root: Path) -> list[Path]:
    files: list[Path] = []
    if not base.is_dir():
        return files
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if _is_excluded(rel):
            continue
        files.append(path)
    return files


def collect(root: Path) -> list[Path]:
    files: list[Path] = []
    missing: list[str] = []
    for rel in WHITELIST_FILES:
        path = root / rel
        if not path.is_file():
            missing.append(rel)
            continue
        files.append(path)
    for rel in WHITELIST_DIRS:
        base = root / rel
        if not base.is_dir():
            missing.append(rel + "/")
            continue
        files.extend(_iter_dir(base, root))
    if missing:
        raise SystemExit("白名单缺失：%s" % ", ".join(missing))
    return files


def scan(path: Path) -> list[dict]:
    findings: list[dict] = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return findings
    for lineno, line in enumerate(text.splitlines(), 1):
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append({"label": label, "line": lineno, "text": line.strip()[:120]})
    return findings


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preview(root: Path) -> tuple[list[Path], list[dict], int]:
    files = collect(root)
    findings: list[dict] = []
    total = 0
    for path in files:
        total += path.stat().st_size
        for item in scan(path):
            findings.append({"file": str(path.relative_to(root)), **item})
    return files, findings, total


def build(root: Path, out_dir: Path, name: str) -> tuple[Path, dict]:
    files = collect(root)

    findings: list[dict] = []
    for path in files:
        for item in scan(path):
            findings.append({"file": str(path.relative_to(root)), **item})
    if findings:
        lines = ["发现疑似敏感信息，已中止："]
        lines += ["  %s:%s  %s  %s" % (f["file"], f["line"], f["label"], f["text"]) for f in findings[:20]]
        raise SystemExit("\n".join(lines))

    if out_dir.exists():
        shutil.rmtree(out_dir)
    package = out_dir / name
    total = 0
    manifest = []
    for path in files:
        rel = path.relative_to(root)
        target = package / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        size = path.stat().st_size
        total += size
        manifest.append({"path": rel.as_posix(), "size": size, "sha256": sha256(path)})

    info = {
        "name": name,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_root": root.name,
        "file_count": len(manifest),
        "total_bytes": total,
        "files": manifest,
    }
    (package / "MANIFEST.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    archive = out_dir / (name + ".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(package.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(out_dir).as_posix())

    return archive, info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="打提交包（白名单 + 体积 + 敏感扫描）")
    parser.add_argument("--out", default="dist/submit")
    parser.add_argument("--name", default="adapt-agent-submit")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--dry-run", action="store_true", help="只清点与扫描，不写文件")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    out_dir = (root / args.out).resolve()

    if args.dry_run:
        files, findings, total = preview(root)
        print("待打包文件：%d" % len(files))
        print("解压后体积：%.2f MB" % (total / 1024 / 1024))
        if findings:
            print("发现疑似敏感信息：%d 处" % len(findings))
            for item in findings[:20]:
                print("  %s:%s  %s" % (item["file"], item["line"], item["label"]))
            return 1
        print("敏感信息扫描通过")
        return 0 if total <= MAX_BYTES else 1

    archive, info = build(root, out_dir, args.name)

    size_mb = info["total_bytes"] / 1024 / 1024
    print("提交包：%s" % archive)
    print("文件数：%d" % info["file_count"])
    print("解压后体积：%.2f MB" % size_mb)
    print("压缩包体积：%.2f MB" % (archive.stat().st_size / 1024 / 1024))
    largest = sorted(info["files"], key=lambda f: f["size"], reverse=True)[:5]
    print("最大的 5 个文件：")
    for item in largest:
        print("  %8.1f KB  %s" % (item["size"] / 1024, item["path"]))

    if info["total_bytes"] > MAX_BYTES:
        print("超出 10 MB 限制", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
