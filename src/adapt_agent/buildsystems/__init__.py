"""构建系统适配器注册表。

M1 只注册 CMake；Autotools / Meson / Make 在后续里程碑加入。
"""

from __future__ import annotations

from pathlib import Path

from .base import BuildAdapter, BuildPaths
from .autotools import AutotoolsAdapter
from .cmake import CmakeAdapter
from .meson import MesonAdapter

ADAPTERS: tuple[BuildAdapter, ...] = (CmakeAdapter(), AutotoolsAdapter(), MesonAdapter())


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


__all__ = ["ADAPTERS", "BuildAdapter", "BuildPaths", "detect_build_system", "get_adapter"]
