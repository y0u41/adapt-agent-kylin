"""系统事实的单一探针：OS、内核、架构、内存、磁盘、swap。

prober / detector / bootstrap / verify_env 以前各读一遍 /proc，返回值还不一致
（有的给 "3.8 GB" 字符串，有的给 3.8 浮点）。这里统一取值，调用方自己格式化。
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from .files import read_text


def os_release_text() -> str:
    return read_text("/etc/kylin-release") or read_text("/etc/os-release")


def pretty_os(os_release: str | None = None) -> str:
    """多行 key=value 里优先取 PRETTY_NAME，否则取第一行。"""
    text = os_release if os_release is not None else os_release_text()
    for line in text.splitlines():
        if line.startswith("PRETTY_NAME="):
            return line.split("=", 1)[1].strip().strip('"')
    lines = text.splitlines()
    return lines[0] if lines else "unknown"


def kernel() -> str:
    return read_text("/proc/sys/kernel/osrelease").strip() or (
        os.uname().release if hasattr(os, "uname") else "unsupported"
    )


def arch() -> str:
    return os.uname().machine if hasattr(os, "uname") else "unsupported"


def mem_total_gb() -> float:
    match = re.search(r"MemTotal:\s+(\d+)\s+kB", read_text("/proc/meminfo"))
    return round(int(match.group(1)) / 1024 / 1024, 1) if match else 0.0


def disk_free_gb(path: str | Path) -> float:
    try:
        return round(shutil.disk_usage(str(path)).free / 1024 ** 3, 1)
    except OSError:
        return 0.0


def disk_total_gb(path: str | Path) -> float:
    try:
        return round(shutil.disk_usage(str(path)).total / 1024 ** 3, 1)
    except OSError:
        return 0.0


def swap_total_gb() -> float:
    """交换空间总量（GB）；从 /proc/swaps 读取。"""
    total_kb = 0
    for line in read_text("/proc/swaps").splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 4:
            try:
                total_kb += int(parts[2])
            except ValueError:
                continue
    return round(total_kb / 1024 / 1024, 1)
