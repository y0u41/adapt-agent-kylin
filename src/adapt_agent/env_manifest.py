"""环境清单（env-manifest）：把"这台机器为构建这个源码需要什么"固化成文件。

生成方式不是等编译报错，而是：
1. 解析源码里的 `find_package` / `pkg_check_modules` / `find_library`；
2. 扫描外部头文件与内嵌 thirdparty（见 `audit_deps`）；
3. 用依赖知识库把声明映射成 apt 包；
4. 按 minimal / full 两种特性模式生成包清单与头文件检查项。

`bootstrap` 生成它，`adapt` 读取并校验它；哈希不匹配或环境不满足就拒绝构建。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .audit_deps import audit_source
from .differ import diff, load_kb
from .planner import build_plan
from .profiler import profile_repo
from .timeutil import now_iso as _now

SCHEMA_VERSION = 1

BUILD_TOOLS = [
    "build-essential",
    "cmake",
    "ninja-build",
    "pkg-config",
    "dpkg-dev",
    "desktop-file-utils",
]

# 构建系统自身的工具链包：不在源码声明里，但 minimal/full 两种模式都必须装上，
# 否则适配器连 configure 都进不去。
BUILD_SYSTEM_TOOL_PACKAGES: dict[str, tuple[str, ...]] = {
    "meson": ("meson", "ninja-build"),
    # 预生成 configure 的 tarball 也需要 libtoolize 通过命令检查；
    # 10-clean 快照不含 libtool，必须由 bootstrap 补齐。
    "autotools": ("libtool",),
    "cmake": (),
    "make": (),
}

# 依赖知识库之外的 Qt/系统开发包。它们不会出现在 find_package 里，
# 但 full 模式编译实际需要（已在 12-08 的 VM 实测中验证）。
FULL_EXTRA_PACKAGES = [
    "qtbase5-dev",
    "qtbase5-dev-tools",
    "qttools5-dev",
    "qttools5-dev-tools",
    "libqt5svg5-dev",
    "libqt5x11extras5-dev",
    "qtbase5-private-dev",
    "libbotan-2-dev",
    "libargon2-dev",
    "zlib1g-dev",
    "libminizip-dev",
    "libqrencode-dev",
    "libpcsclite-dev",
    "libusb-1.0-0-dev",
    "libx11-dev",
    "libxi-dev",
    "libxtst-dev",
    "libreadline-dev",
]

# 包 → 头文件检查模式（glob）。用于在编译前确认开发包真的装上了。
PACKAGE_HEADERS: dict[str, list[str]] = {
    "qtbase5-dev": ["/usr/include/*/qt5/QtCore/qglobal.h"],
    "qtbase5-dev-tools": [],
    "qttools5-dev": ["/usr/include/*/qt5/QtHelp/*.h"],
    "qttools5-dev-tools": [],
    "libqt5svg5-dev": ["/usr/include/*/qt5/QtSvg/*.h"],
    "libqt5x11extras5-dev": ["/usr/include/*/qt5/QtX11Extras/*.h"],
    "qtbase5-private-dev": [
        "/usr/include/*/qt5/QtGui/*/QtGui/qpa/qplatformnativeinterface.h"
    ],
    "libbotan-2-dev": ["/usr/include/botan-2/botan/botan.h"],
    "libargon2-dev": ["/usr/include/argon2.h"],
    "zlib1g-dev": ["/usr/include/zlib.h"],
    "libminizip-dev": ["/usr/include/minizip/unzip.h"],
    "libqrencode-dev": ["/usr/include/qrencode.h"],
    "libpcsclite-dev": ["/usr/include/PCSC/winscard.h", "/usr/include/PCSC/pcsclite.h"],
    "libusb-1.0-0-dev": ["/usr/include/libusb-1.0/libusb.h"],
    "libx11-dev": ["/usr/include/X11/Xlib.h"],
    "libxi-dev": ["/usr/include/X11/extensions/XInput2.h"],
    "libxtst-dev": ["/usr/include/X11/extensions/XTest.h"],
    "libreadline-dev": ["/usr/include/readline/readline.h"],
    "libssl-dev": ["/usr/include/openssl/ssl.h"],
    "libgcrypt20-dev": ["/usr/include/gcrypt.h"],
    "libmicrohttpd-dev": ["/usr/include/microhttpd.h"],
    "libboost-dev": [],
}

# 命令名 → 说明。构建链路会直接调用它们。
BASE_COMMANDS = [
    "gcc",
    "g++",
    "pkg-config",
    "dpkg-deb",
    "dpkg-shlibdeps",
    "desktop-file-validate",
    "sha256sum",
]

# 各构建系统额外需要的命令；缺了会在 bootstrap 阶段报出来。
# 不再把 cmake 写死成所有项目的硬要求：纯 Meson/Make 的机器不该因此被判不达标。
BUILD_SYSTEM_COMMANDS: dict[str, tuple[str, ...]] = {
    "cmake": ("cmake", "ninja"),
    "autotools": ("make", "autoconf", "automake", "libtoolize", "grep", "sed"),
    "meson": ("meson", "ninja"),
    "make": ("make",),
}

# 兼容旧引用：默认仍按 CMake 项目给出完整集合。
REQUIRED_COMMANDS = BASE_COMMANDS + list(BUILD_SYSTEM_COMMANDS["cmake"])


def commands_for(build_system: str) -> list[str]:
    return BASE_COMMANDS + list(BUILD_SYSTEM_COMMANDS.get(build_system, ()))


def declared_meson_version(root: Path) -> str:
    """从 meson.build 读取 `meson_version: '>=x.y.z'`；没有声明返回空串。"""
    path = root / "meson.build"
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    match = re.search(r"meson_version\s*:\s*['\"]([^'\"]+)['\"]", text)
    return match.group(1).strip() if match else ""


def tool_requirements(build_system: str, root: Path) -> dict:
    """工具版本要求：跟构建系统绑定，避免要求无关工具。"""
    tools: dict[str, str] = {"gcc": "any", "g++": "any"}
    if build_system in {"cmake", "meson"}:
        tools["ninja"] = "any"
    if build_system == "cmake":
        tools["cmake"] = ">=3.16"
    if build_system == "meson":
        tools["meson"] = declared_meson_version(root) or "any"
    return tools


def _plan_packages(src: Path, extra_packages: list[str] | None = None) -> dict:
    """用"空环境"跑 planner，得到两种模式实际会安装的包。

    直接复用 planner 的特性开关过滤逻辑，保证 manifest 与 adapt 的计划一致：
    minimal 不会把 YubiKey/KeeShare 的依赖算进来，full 才需要。
    """
    profile = profile_repo(src)
    empty_env = {"platform": "linux", "apt": {}, "pkg_config": {}}
    result = diff(profile, empty_env, load_kb())
    out: dict[str, list[str]] = {}
    for mode in ("minimal", "full"):
        plan = build_plan(profile, result, feature_mode=mode, extra_packages=extra_packages)
        out[mode] = list(plan.install_packages)
    return out


def _headers_for(packages: list[str]) -> list[dict]:
    checks: list[dict] = []
    for pkg in packages:
        for pattern in PACKAGE_HEADERS.get(pkg, []):
            checks.append({"package": pkg, "pattern": pattern})
    return checks


def build_manifest(
    src: str | Path,
    extra_packages: list[str] | None = None,
    archive: str | Path | None = None,
) -> dict:
    root = Path(src).resolve()
    if not root.is_dir():
        raise NotADirectoryError("源码目录不存在: %s" % root)

    audit = audit_source(root)
    planned = _plan_packages(root, extra_packages)
    hidden = {item["package"] for item in audit["hidden_packages"]}
    extra = set(extra_packages or [])
    tool_packages = BUILD_SYSTEM_TOOL_PACKAGES.get(audit["build_system"], ())

    minimal = sorted(set(planned["minimal"]) | extra | set(tool_packages))
    full = sorted(
        set(planned["full"])
        | set(FULL_EXTRA_PACKAGES)
        | hidden
        | extra
        | set(tool_packages)
    )

    source: dict = {
        "root": str(root),
        "build_system": audit["build_system"],
    }
    if archive:
        archive_path = Path(archive).resolve()
        source["archive"] = {
            "path": str(archive_path),
            "sha256": sha256_file(archive_path) if archive_path.exists() else "",
        }

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "tool_version": _tool_version(),
        "generated_at": _now(),
        "source": source,
        "audit": {
            "declares": audit["declares"],
            "find_packages": audit["find_packages"],
            "includes": audit["includes"],
            "thirdparty": audit["thirdparty"],
            "features": audit["features"],
            "hidden_packages": audit["hidden_packages"],
        },
        "profiles": {
            "minimal": {
                "apt": minimal,
                "headers": _headers_for(minimal),
            },
            "full": {
                "apt": full,
                "headers": _headers_for(full),
            },
        },
        "checks": {
            "commands": commands_for(audit["build_system"]),
            "tools": tool_requirements(audit["build_system"], root),
        },
    }
    manifest["manifest_hash"] = manifest_hash(manifest)
    return manifest


def manifest_hash(manifest: dict) -> str:
    payload = {
        k: v
        for k, v in manifest.items()
        if k not in {"generated_at", "manifest_hash"}
    }
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def dump_manifest(manifest: dict, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_manifest(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_manifest(manifest: dict) -> list[str]:
    problems: list[str] = []
    if manifest.get("schema_version") != SCHEMA_VERSION:
        problems.append("manifest schema_version 不是 %s" % SCHEMA_VERSION)
    current_tool = _tool_version()
    recorded_tool = manifest.get("tool_version", "")
    if recorded_tool and recorded_tool != current_tool:
        problems.append(
            "manifest tool_version=%s 与当前工具=%s 不一致（请重跑 bootstrap）"
            % (recorded_tool, current_tool)
        )
    expected = manifest.get("manifest_hash", "")
    if not expected:
        problems.append("manifest 缺少 manifest_hash")
    elif expected != manifest_hash(manifest):
        problems.append("manifest_hash 不匹配（文件被修改过）")
    profiles = manifest.get("profiles") or {}
    for mode in ("minimal", "full"):
        if mode not in profiles:
            problems.append("manifest 缺少 %s 配置" % mode)
    return problems


def profile_packages(manifest: dict, mode: str) -> list[str]:
    profiles = manifest.get("profiles") or {}
    if mode not in profiles:
        raise KeyError("manifest 中没有 %s 配置" % mode)
    return list(profiles[mode].get("apt", []))


def profile_headers(manifest: dict, mode: str) -> list[dict]:
    profiles = manifest.get("profiles") or {}
    if mode not in profiles:
        raise KeyError("manifest 中没有 %s 配置" % mode)
    return list(profiles[mode].get("headers", []))


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _tool_version() -> str:
    try:
        from . import __version__

        return __version__
    except Exception:  # pragma: no cover - 极端情况
        return "unknown"
