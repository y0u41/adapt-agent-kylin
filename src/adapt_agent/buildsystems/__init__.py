"""构建系统适配器注册表。

新增适配器只需在这里注册；检测、bootstrap、CLI 与报告都从 ADAPTERS 读取，
错误信息里的“支持哪些构建系统”也自动跟随，不再手工维护字符串。
"""

from __future__ import annotations

from pathlib import Path

from .base import BuildAdapter, BuildPaths
from .autotools import AutotoolsAdapter
from .cmake import CmakeAdapter
from .make import MakeAdapter
from .meson import MesonAdapter

# 顺序即优先级：同时存在多种构建文件时，优先用更"声明式"的那套。
# 例如 zlib 同时带 CMakeLists.txt 与 Makefile，走 CMake；lz4 只有 Makefile，走 Make。
ADAPTERS: tuple[BuildAdapter, ...] = (
    CmakeAdapter(),
    AutotoolsAdapter(),
    MesonAdapter(),
    MakeAdapter(),
)


def detect_build_system(src: Path) -> BuildAdapter | None:
    """返回第一个识别成功的适配器；都不匹配返回 None。"""
    for adapter in ADAPTERS:
        if adapter.detect(src):
            return adapter
    return None


def get_adapter(name: str) -> BuildAdapter:
    for adapter in ADAPTERS:
        if adapter.name == name:
            return adapter
    raise KeyError("未注册的构建系统: %s" % name)


def supported_names() -> list[str]:
    """已注册构建系统的展示名列表，用于错误信息与诊断输出。"""
    return [adapter.display_name for adapter in ADAPTERS]


def supported_text() -> str:
    return "/".join(supported_names())


__all__ = [
    "ADAPTERS",
    "BuildAdapter",
    "BuildPaths",
    "detect_build_system",
    "get_adapter",
    "supported_names",
    "supported_text",
]
