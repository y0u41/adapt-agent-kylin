"""源码依赖审计：把 CMake 声明之外的隐藏依赖显式挖出来。

为什么需要它：
- `find_package` 只覆盖 CMake 显式声明的依赖；
- KeePassXC 的 YubiKey 内置 ykcore 用 `find_library(USB ...)` 找 libusb，
  AutoType 直接 `#include <qpa/qplatformnativeinterface.h>`（Qt 私有头），
  这些都不会出现在普通依赖清单里，只有编译到那一行才报错。

本模块只读源码，不执行任何脚本。输出的审计结果会写进 `env-manifest.json`，
由 bootstrap 在构建前检查，避免"跑到一半才缺包"。
"""

from __future__ import annotations

import re
from fnmatch import fnmatch
from pathlib import Path

from .profiler import profile_repo

SKIP_DIRS = {
    ".git", ".svn", ".hg", "build", "_build", "node_modules",
    "__pycache__", ".pytest_cache", "dist", "stage", "vendor",
}

SOURCE_SUFFIXES = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx"}
MAX_FILES = 8000
MAX_FILE_BYTES = 1024 * 1024

INCLUDE_RE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]')

# 外部头文件 → apt 包 + 头文件检查模式。
# 只收录能明确归因的系统第三方头；工程内部头不匹配。
HEADER_PACKAGES: dict[str, dict] = {
    "botan-2/": {
        "package": "libbotan-2-dev",
        "header": "/usr/include/botan-2/botan/botan.h",
    },
    "argon2.h": {
        "package": "libargon2-dev",
        "header": "/usr/include/argon2.h",
    },
    "minizip/": {
        "package": "libminizip-dev",
        "header": "/usr/include/minizip/unzip.h",
    },
    "qrencode.h": {
        "package": "libqrencode-dev",
        "header": "/usr/include/qrencode.h",
    },
    "winscard.h": {
        "package": "libpcsclite-dev",
        "header": "/usr/include/PCSC/winscard.h",
    },
    "pcsclite.h": {
        "package": "libpcsclite-dev",
        "header": "/usr/include/PCSC/pcsclite.h",
    },
    "libusb.h": {
        "package": "libusb-1.0-0-dev",
        "header": "/usr/include/libusb-1.0/libusb.h",
    },
    "qpa/qplatformnativeinterface.h": {
        "package": "qtbase5-private-dev",
        "header": "/usr/include/*/qt5/QtGui/*/QtGui/qpa/qplatformnativeinterface.h",
    },
    "X11/": {
        "package": "libx11-dev",
        "header": "/usr/include/X11/Xlib.h",
    },
    "X11/extensions/XTest.h": {
        "package": "libxtst-dev",
        "header": "/usr/include/X11/extensions/XTest.h",
    },
    "X11/extensions/XInput2.h": {
        "package": "libxi-dev",
        "header": "/usr/include/X11/extensions/XInput2.h",
    },
    "readline/": {
        "package": "libreadline-dev",
        "header": "/usr/include/readline/readline.h",
    },
    "zlib.h": {
        "package": "zlib1g-dev",
        "header": "/usr/include/zlib.h",
    },
    "openssl/": {
        "package": "libssl-dev",
        "header": "/usr/include/openssl/ssl.h",
    },
}

# 构建目录里常见的第三方内嵌目录；命中时提示需要额外审计。
THIRDPARTY_DIRS = ("thirdparty", "3rdparty", "ext", "vendor", "src/thirdparty", "src/3rdparty")


def _read(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _walk_sources(root: Path) -> list[Path]:
    found: list[Path] = []
    for path in root.rglob("*"):
        if len(found) >= MAX_FILES:
            break
        if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        rel_parts = path.relative_to(root).parts[:-1]
        if any(part in SKIP_DIRS or fnmatch(part, ".*") for part in rel_parts):
            continue
        found.append(path)
    return found


def _match_header(header: str) -> dict | None:
    """最长前缀优先，避免 X11/extensions/XTest.h 被 X11/ 抢先匹配。"""
    for key in sorted(HEADER_PACKAGES, key=len, reverse=True):
        if header == key or header.startswith(key):
            return HEADER_PACKAGES[key]
    return None


def scan_includes(root: Path) -> list[dict]:
    found: list[dict] = []
    for path in _walk_sources(root):
        text = _read(path)
        if not text:
            continue
        rel = path.relative_to(root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            match = INCLUDE_RE.match(line)
            if not match:
                continue
            header = match.group(1)
            entry = _match_header(header)
            if not entry:
                continue
            found.append(
                {
                    "header": header,
                    "package": entry["package"],
                    "header_check": entry["header"],
                    "file": rel,
                    "line": lineno,
                }
            )
    # 同一 header/package 只保留首个证据，避免 manifest 膨胀
    dedup: dict[str, dict] = {}
    for item in found:
        dedup.setdefault(item["package"], item)
    return sorted(dedup.values(), key=lambda i: i["package"])


def scan_thirdparty(root: Path) -> list[dict]:
    out: list[dict] = []
    for rel in THIRDPARTY_DIRS:
        path = root / rel
        if not path.is_dir():
            continue
        files = [p for p in path.rglob("*") if p.is_file()][:50]
        out.append(
            {
                "path": rel,
                "file_count_sample": len(files),
                "note": "内嵌第三方代码，依赖需人工复核" if files else "空目录",
            }
        )
    return out


def _feature_options(profile) -> list[dict]:
    return [
        {"name": opt["name"], "default": opt.get("default") or "", "file": opt.get("file", "")}
        for opt in profile.cmake_options
        if str(opt.get("name", "")).startswith("WITH_XC_")
    ]


def audit_source(src: str | Path) -> dict:
    """返回源码依赖审计结果（不依赖当前机器已装什么）。"""
    root = Path(src).resolve()
    profile = profile_repo(root)
    includes = scan_includes(root)
    thirdparty = scan_thirdparty(root)

    hidden_packages: dict[str, str] = {}
    for item in includes:
        hidden_packages.setdefault(item["package"], item["header"])
    for entry in thirdparty:
        if "ykcore" in entry["path"] or (root / "src" / "ykcore").is_dir():
            hidden_packages.setdefault("libusb-1.0-0-dev", HEADER_PACKAGES["libusb.h"]["header"])

    declares = sorted(
        {
            d.name
            for d in profile.find_packages
            if d.kind in {"cmake", "pkgconfig", "library"}
        }
    )
    return {
        "build_system": profile.build_system,
        "declares": declares,
        "find_packages": [
            {
                "name": d.name,
                "kind": d.kind,
                "required": d.required,
                "version": d.version,
                "components": d.components,
                "guarded_by": d.guarded_by,
                "file": d.file,
            }
            for d in profile.find_packages
        ],
        "includes": includes,
        "thirdparty": thirdparty,
        "features": _feature_options(profile),
        "hidden_packages": [
            {"package": pkg, "evidence": header, "source": "include/thirdparty"}
            for pkg, header in sorted(hidden_packages.items())
        ],
    }
