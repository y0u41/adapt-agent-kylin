"""依赖映射：错误/头文件/库名 → apt 包。

映射只保存在 deps-kb.json；命中才装，未命中必须升级，不猜。
"""

from __future__ import annotations

import re

# 头文件 / 库名 → apt 包：构建失败时的保守映射，命中才装，未命中就升级。
from .. import kb as knowledge

HEADER_PACKAGES = {
    key: entry["package"]
    for key, entry in knowledge.load().get("headers", {}).items()
    if not key.startswith("@") and entry.get("package")
}

LIB_PACKAGES = dict(knowledge.load().get("libraries", {}))

MISSING_DEP_PATTERNS = [
    re.compile(r"Could NOT find ([A-Za-z0-9_]+)"),
    re.compile(r'Could not find a package configuration file provided by "([^"]+)"'),
    re.compile(r'Package "([^"]+)" not found'),
]


def diagnose_build_packages(text: str) -> list[str]:
    """从构建日志推断缺失包；只返回知识库能确认的映射。"""
    packages: set[str] = set()
    for header, pkg in HEADER_PACKAGES.items():
        if header in text:
            packages.add(pkg)
    for match in re.findall(r"cannot find -l([A-Za-z0-9_.+-]+)", text):
        pkg = knowledge.library_package(match)
        if pkg:
            packages.add(pkg)
    for match in re.findall(r"fatal error:\s*([^:\s]+\.h)", text):
        for key, pkg in HEADER_PACKAGES.items():
            if match.endswith(key.lstrip("/")) or key.strip("/") in match:
                packages.add(pkg)
    return sorted(packages)


def kb_lookup(kb: dict, name: str) -> dict | None:
    """按 find_package 名查知识库；大小写不敏感。"""
    return knowledge.lookup(name, kb)
