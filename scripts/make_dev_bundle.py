#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打 VM 验收包：dist/dev/adapt-agent-v0.4-dev.zip

与 make_adapt_bundle.py（tar.gz，面向交付）不同，这个包是"开发中给 VM 试跑"的，
结构保持仓库布局（src/adapt_agent），解压即可 `bash run.sh`。

包内额外写入 BUILD-INFO，记录提交号/打包时间/已注册构建系统。
VM 上用 `bash run.sh --version` 就能确认手里是不是最新的包，
避免"改了代码但 VM 还在跑旧包"这类假故障。

用法：
    python scripts/make_dev_bundle.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "adapt-agent-v0.4-dev"
OUT = ROOT / "dist" / "dev" / (NAME + ".zip")
SRC_PKG = ROOT / "src" / "adapt_agent"
EXTRAS = (
    "run.sh",
    "pyproject.toml",
    "scripts/compare_engines.py",
    "scripts/final_matrix.sh",
    "scripts/matrix_row.py",
)
SKIP_DIRS = {"__pycache__", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def _git(*args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(ROOT), capture_output=True, text=True, check=False
        )
    except OSError:
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _version() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from adapt_agent import __version__

        return __version__
    except Exception:  # pragma: no cover - 打包环境异常时降级
        return "unknown"
    finally:
        sys.path.pop(0)


def _adapters() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from adapt_agent.buildsystems import supported_text

        return supported_text()
    except Exception:  # pragma: no cover
        return "unknown"
    finally:
        sys.path.pop(0)


def build_info() -> str:
    commit = _git("rev-parse", "--short", "HEAD") or "unknown"
    subject = _git("log", "-1", "--pretty=%s") or "unknown"
    dirty = "dirty" if _git("status", "--porcelain") else "clean"
    return "\n".join(
        [
            "name=%s" % NAME,
            "version=%s" % _version(),
            "commit=%s" % commit,
            "commit_subject=%s" % subject,
            "worktree=%s" % dirty,
            "packed_at=%s" % datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "adapters=%s" % _adapters(),
        ]
    ) + "\n"


def _add(zf: zipfile.ZipFile, arcname: str, data: bytes, date_time: tuple) -> None:
    """保留 0644 权限位，避免 VM 上出现 000 权限的怪文件。"""
    info = zipfile.ZipInfo(arcname, date_time)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o644 & 0xFFFF) << 16
    zf.writestr(info, data)


def collect() -> list[tuple[Path, str]]:
    entries: list[tuple[Path, str]] = []
    for path in sorted(SRC_PKG.rglob("*")):
        if not path.is_file():
            continue
        if SKIP_DIRS & set(path.parts) or path.suffix in SKIP_SUFFIXES:
            continue
        entries.append((path, path.relative_to(ROOT).as_posix()))
    for extra in EXTRAS:
        path = ROOT / extra
        if path.is_file():
            entries.append((path, extra))
    return entries


def main() -> int:
    if not SRC_PKG.exists():
        raise SystemExit("缺少 %s" % SRC_PKG)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    entries = collect()
    info = build_info()

    now = datetime.now()
    date_time = (now.year, now.month, now.day, now.hour, now.minute, now.second - now.second % 2)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, arcname in entries:
            _add(zf, "%s/%s" % (NAME, arcname), path.read_bytes(), date_time)
        _add(zf, "%s/BUILD-INFO" % NAME, info.encode("utf-8"), date_time)

    digest = hashlib.sha256(OUT.read_bytes()).hexdigest().upper()
    print("输出  : %s" % OUT)
    print("大小  : %.1f KB" % (OUT.stat().st_size / 1024))
    print("条目  : %d" % (len(entries) + 1))
    print("SHA256: %s" % digest)
    print("---- BUILD-INFO ----")
    print(info, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
