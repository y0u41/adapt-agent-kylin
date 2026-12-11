"""依赖映射：错误/头文件/库名 → apt 包。

这些映射是 resolver 的资产：命中才装，未命中必须升级，不猜。
"""

from __future__ import annotations

import re

# 头文件 / 库名 → apt 包：构建失败时的保守映射，命中才装，未命中就升级。
HEADER_PACKAGES = {
    "openssl/": "libssl-dev",
    "botan-2/": "libbotan-2-dev",
    "argon2.h": "libargon2-dev",
    "minizip/": "libminizip-dev",
    "qrencode.h": "libqrencode-dev",
    "winscard.h": "libpcsclite-dev",
    "readline/": "libreadline-dev",
    "zlib.h": "zlib1g-dev",
    "quazip": "libquazip5-dev",
    "microhttpd.h": "libmicrohttpd-dev",
    "X11/": "libx11-dev",
    "X11/extensions/XTest.h": "libxtst-dev",
    "X11/extensions/XInput2.h": "libxi-dev",
    "qpa/qplatformnativeinterface.h": "qtbase5-private-dev",
}

LIB_PACKAGES = {
    "botan-2": "libbotan-2-dev",
    "argon2": "libargon2-dev",
    "minizip": "libminizip-dev",
    "qrencode": "libqrencode-dev",
    "pcsclite": "libpcsclite-dev",
    "readline": "libreadline-dev",
    "z": "zlib1g-dev",
    "quazip5": "libquazip5-dev",
    "microhttpd": "libmicrohttpd-dev",
    "X11": "libx11-dev",
    "Xtst": "libxtst-dev",
    "Xi": "libxi-dev",
    "ssl": "libssl-dev",
    "crypto": "libssl-dev",
}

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
        if match in LIB_PACKAGES:
            packages.add(LIB_PACKAGES[match])
    for match in re.findall(r"fatal error:\s*([^:\s]+\.h)", text):
        for key, pkg in HEADER_PACKAGES.items():
            if match.endswith(key.lstrip("/")) or key.strip("/") in match:
                packages.add(pkg)
    return sorted(packages)


def kb_lookup(kb: dict, name: str) -> dict | None:
    """按 find_package 名查知识库；大小写不敏感。"""
    for entry in kb.get("mappings", []):
        if entry.get("find_package", "").lower() == name.lower():
            return entry
    return None
