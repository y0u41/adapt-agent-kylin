"""文件与哈希的共用工具：整个包里只有这一份实现。"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def load_json(path: str | Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def read_text(path: str | Path, max_bytes: int | None = None, default: str = "") -> str:
    """读文本；文件过大或读不到时返回 default，不抛异常。"""
    try:
        target = Path(path)
        if max_bytes is not None and target.stat().st_size > max_bytes:
            return default
        return target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def tail_text(path: str | Path, max_chars: int = 4000) -> str:
    """只读文件尾部，避免把几十 MB 的构建日志读进内存。"""
    target = Path(path)
    if not target.exists():
        return ""
    size = target.stat().st_size
    with target.open("rb") as fh:
        if size > max_chars:
            fh.seek(-max_chars, os.SEEK_END)
        data = fh.read()
    return data.decode("utf-8", errors="replace")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


HASH_SKIP_DIRS = {
    ".git", ".svn", ".hg", "build", "_build", "node_modules",
    "__pycache__", ".pytest_cache", "dist", "stage",
}


def hash_tree(root: str | Path) -> str:
    """源码树内容哈希；跳过 VCS 与构建目录，路径与文件内容都参与。"""
    base = Path(root)
    digest = hashlib.sha256()
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel_path = path.relative_to(base)
        if any(part in HASH_SKIP_DIRS for part in rel_path.parts[:-1]):
            continue
        digest.update(str(rel_path).replace(os.sep, "/").encode("utf-8"))
        digest.update(b"\0")
        try:
            digest.update(path.read_bytes())
        except OSError:
            continue
        digest.update(b"\0")
    return digest.hexdigest()
