"""源码与构建系统检测。

detector 层只回答三个问题：
1. 源码目录是否可用；
2. 由哪个构建系统适配器接管；
3. 当前环境是否具备它的工具链。
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from ..buildsystems import BuildAdapter, detect_build_system, supported_text
from ..runner import which


@dataclass
class Detection:
    adapter: BuildAdapter | None
    build_system: str = ""
    files: list[str] = field(default_factory=list)

    @property
    def supported(self) -> bool:
        return self.adapter is not None


@dataclass
class PreflightReport:
    detection: Detection
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    environment: dict = field(default_factory=dict)


def detect_source(src: Path) -> Detection:
    adapter = detect_build_system(src)
    if adapter is None:
        return Detection(adapter=None)
    return Detection(adapter=adapter, build_system=adapter.name)


def _os_release() -> str:
    try:
        text = Path("/etc/os-release").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'PRETTY_NAME="?([^"\n]+)"?', text)
        return m.group(1) if m else ""
    except OSError:
        return ""


def _mem_total() -> str:
    try:
        text = Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"MemTotal:\s+(\d+)\s+kB", text)
        if m:
            return "%.1f GB" % (int(m.group(1)) / 1024 / 1024)
    except OSError:
        pass
    return ""


def _disk_free(path: Path) -> str:
    try:
        usage = shutil.disk_usage(path)
        return "%.1f GB free / %.1f GB" % (usage.free / 1e9, usage.total / 1e9)
    except OSError:
        return ""


def environment_snapshot(out: Path) -> dict:
    """保持与 v0.3 相同的字段与顺序，避免 state 漂移。"""
    return {
        "os_release": _os_release(),
        "kernel": os.uname().release if hasattr(os, "uname") else "",
        "arch": os.uname().machine if hasattr(os, "uname") else "",
        "mem_total": _mem_total(),
        "disk": _disk_free(out),
        "tools": {
            t: which(t) or ""
            for t in (
                "cmake",
                "ninja",
                "gcc",
                "g++",
                "pkg-config",
                "dpkg-deb",
                "dpkg-shlibdeps",
            )
        },
    }


def inspect_source(src: Path, out: Path) -> PreflightReport:
    """启动前检查；不读写 pipeline 状态。"""
    detection = detect_source(src)
    problems: list[str] = []
    warnings: list[str] = []

    if not src.is_dir():
        problems.append("源码目录不存在: %s" % src)
        required = {"gcc", "g++", "pkg-config"}
    elif detection.adapter is None:
        problems.append(
            "源码目录缺少受支持的构建系统（当前支持 %s）: %s"
            % (supported_text(), src)
        )
        required = {"gcc", "g++", "pkg-config"}
    else:
        required = set(detection.adapter.required_tools()) | {"gcc", "g++", "pkg-config"}

    for tool in sorted(required):
        if which(tool) is None:
            problems.append("缺少工具: %s" % tool)
    if which("dpkg-deb") is None:
        problems.append("缺少 dpkg-deb（无法打包）")

    free = shutil.disk_usage(out).free if out.exists() else 0
    if free and free < 2 * 1024**3:
        problems.append("输出目录可用空间不足 2 GB")

    return PreflightReport(
        detection=detection,
        problems=problems,
        warnings=warnings,
        environment=environment_snapshot(out),
    )
