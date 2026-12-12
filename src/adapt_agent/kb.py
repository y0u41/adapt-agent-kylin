"""依赖知识库的唯一访问入口。

所有包名、头文件、库名和项目特性都来自 `data/deps-kb.json`；
代码里不再写死 `WITH_XC_*` 或 `libqt5*-dev` 这类项目专属知识。
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

KB_PATH = Path(__file__).parent / "data" / "deps-kb.json"

EMPTY_PROJECT: dict = {}


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads(KB_PATH.read_text(encoding="utf-8"))


def lookup(name: str, kb: dict | None = None) -> dict | None:
    data = kb or load()
    for entry in data.get("mappings", []):
        if entry.get("find_package", "").lower() == name.lower():
            return entry
    return None


def header_entry(header: str, kb: dict | None = None) -> dict | None:
    data = kb or load()
    headers = data.get("headers", {})
    for key in sorted(headers, key=len, reverse=True):
        if header == key or header.startswith(key):
            return headers[key]
    return None


def headers_by_package(kb: dict | None = None) -> dict[str, list[str]]:
    data = kb or load()
    result: dict[str, list[str]] = {}
    for entry in data.get("headers", {}).values():
        package = entry.get("package")
        pattern = entry.get("header_check") or entry.get("header")
        if package and pattern:
            result.setdefault(package, []).append(pattern)
    return result


def library_package(name: str, kb: dict | None = None) -> str:
    return (kb or load()).get("libraries", {}).get(name, "")


def build_tools(kb: dict | None = None) -> list[str]:
    return list((kb or load()).get("build_tools", []))


def project(name: str, kb: dict | None = None) -> dict:
    return (kb or load()).get("projects", {}).get(name, EMPTY_PROJECT)


def project_for_root(root: str | Path, kb: dict | None = None) -> dict:
    """从 `keepassxc-2.7.4` 这样的目录名取项目配置；没有配置时返回空。"""
    name = re.sub(r"[-_]v?\d.*$", "", Path(root).name).lower()
    return project(name, kb)
