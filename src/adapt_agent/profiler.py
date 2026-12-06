"""源码工程感知：识别构建系统、抽取依赖声明、收集关键文件。

设计约束（初赛 MVP）：
- 只读，不执行任何源码中的脚本；
- 对超大仓库有上限保护（文件数、单文件大小）；
- 输出结构固定，便于后续 LLM 作为上下文包使用。
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from fnmatch import fnmatch as name_matches
from pathlib import Path

SKIP_DIRS = {
    ".git", ".svn", ".hg", "build", "_build", "node_modules",
    "thirdparty", "3rdparty", "ext", "vendor", ".github", ".gitlab",
}

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_CMAKE_FILES = 400
MAX_SCAN_FILES = 20000

FIND_PACKAGE_RE = re.compile(r"find_package\s*\(\s*([A-Za-z0-9_]+)([^)]*)", re.S)
PKG_CHECK_RE = re.compile(r"pkg_check_modules\s*\(\s*([A-Za-z0-9_]+)([^)]*)", re.S)
FIND_LIBRARY_RE = re.compile(r"find_library\s*\(\s*([A-Za-z0-9_]+)\s+NAMES\s+([^)]*)", re.S)
MIN_VERSION_RE = re.compile(r"cmake_minimum_required\s*\(\s*VERSION\s+([0-9.]+)", re.I)
OPTION_RE = re.compile(r"option\s*\(\s*([A-Za-z0-9_]+)\s+\"([^\"]*)\"\s*([A-Za-z0-9_]+)?")
APT_HINT_RE = re.compile(r"apt(?:-get)?\s+install\s+([^\n`]+)", re.I)
VERSION_TOKEN_RE = re.compile(r"^\d+(?:\.\d+)*$")
IF_RE = re.compile(r"^\s*if\s*\(", re.I)
ENDIF_RE = re.compile(r"^\s*endif\s*\(", re.I)


@dataclass
class FindPackage:
    name: str
    version: str | None
    required: bool
    components: list[str] = field(default_factory=list)
    guarded_by: str | None = None
    file: str = ""
    kind: str = "cmake"  # cmake | pkgconfig | library


@dataclass
class RepoProfile:
    root: str
    build_system: str
    build_system_files: list[str]
    cmake_min_version: str | None
    find_packages: list[FindPackage]
    cmake_options: list[dict]
    debian_build_depends: list[str]
    apt_hints: list[str]
    key_files: list[str]
    stats: dict

    def to_dict(self) -> dict:
        data = asdict(self)
        return data


def _read(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _walk_files(root: Path, patterns: set[str], limit: int = MAX_CMAKE_FILES) -> list[Path]:
    """按文件名通配符收集文件（如 CMakeLists.txt / *.cmake / *.desktop）。"""
    found: list[Path] = []
    for path in root.rglob("*"):
        if len(found) >= limit:
            break
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        if any(name_matches(path.name, pattern) for pattern in patterns):
            found.append(path)
    return found


# find_package 的关键字：出现在 COMPONENTS 之后时表示组件列表结束。
# 不识别这些关键字会把 HINTS 的路径当成组件名（KeePassXC 的 Qt5 声明就会这样）。
FIND_KEYWORDS = {
    "REQUIRED", "QUIET", "COMPONENTS", "OPTIONAL_COMPONENTS", "CONFIG", "MODULE",
    "NO_MODULE", "NAMES", "HINTS", "PATHS", "PATH_SUFFIXES", "BUILD_EXPORT",
}


def _parse_find_args(raw: str) -> tuple[str | None, bool, list[str]]:
    tokens = raw.replace("\n", " ").split()
    upper = [t.upper() for t in tokens]
    required = "REQUIRED" in upper
    components: list[str] = []
    if "COMPONENTS" in upper:
        idx = upper.index("COMPONENTS")
        for token in tokens[idx + 1:]:
            if token.upper() in FIND_KEYWORDS:
                break
            # 跳过变量占位与路径：它们不是组件名
            if token.startswith(("$", "/")):
                continue
            components.append(token)
    version = next((t for t in tokens if VERSION_TOKEN_RE.match(t)), None)
    return version, required, components


def _split_modules(raw: str) -> list[tuple[str, str | None]]:
    """把 'libfoo>=1.2 libbar' 拆成 [(libfoo, 1.2), (libbar, None)]。"""
    out: list[tuple[str, str | None]] = []
    skip = {"REQUIRED", "QUIET", "IMPORTED_TARGET", "GLOBAL", "NO_CMAKE_PATH"}
    for token in raw.replace("\n", " ").split():
        if token.upper() in skip or token.startswith("$"):
            continue
        name, _, version = token.partition(">=")
        name = name.split("=")[0].strip()
        if re.match(r"^[A-Za-z0-9_.+-]+$", name):
            out.append((name, version.strip() or None))
    return out


def _find_packages_in(text: str, rel_file: str, is_find_module: bool = False) -> list[FindPackage]:
    """解析 CMake 依赖声明。

    is_find_module=True 时跳过 find_library/pkg_check_modules：
    这些是工程自带的 FindXxx.cmake 内部探测逻辑，对应的 find_package(Xxx) 已经声明过，
    重复统计只会制造噪音。
    """
    results: list[FindPackage] = []
    guard_stack: list[str] = []
    lines = text.splitlines()
    for line in lines:
        stripped = line.strip()
        if IF_RE.match(line):
            guard_stack.append(stripped)
        elif ENDIF_RE.match(line):
            if guard_stack:
                guard_stack.pop()
        guard = guard_stack[-1] if guard_stack else None

        for match in FIND_PACKAGE_RE.finditer(line):
            name, raw_args = match.group(1), match.group(2)
            version, required, components = _parse_find_args(raw_args)
            results.append(
                FindPackage(
                    name=name,
                    version=version,
                    required=required,
                    components=components,
                    guarded_by=guard,
                    file=rel_file,
                )
            )

        for match in PKG_CHECK_RE.finditer(line):
            if is_find_module:
                continue
            # pkg_check_modules(VAR liba libb>=1.2)
            for module, version in _split_modules(match.group(2)):
                results.append(
                    FindPackage(
                        name=module,
                        version=version,
                        required=True,
                        guarded_by=guard,
                        file=rel_file,
                        kind="pkgconfig",
                    )
                )

        for match in FIND_LIBRARY_RE.finditer(line):
            if is_find_module:
                continue
            # find_library(VAR NAMES argon2) —— 链接库，缺了通常编译期才报错
            for lib, version in _split_modules(match.group(2)):
                results.append(
                    FindPackage(
                        name=lib,
                        version=version,
                        required=True,
                        guarded_by=guard,
                        file=rel_file,
                        kind="library",
                    )
                )
    return results


def _parse_debian_control(text: str) -> list[str]:
    deps: list[str] = []
    current_key = ""
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw[0] in " \t" and current_key.startswith("Build-Depends"):
            for item in raw.replace("\t", " ").split(","):
                deps.append(_clean_dep(item))
        elif ":" in raw:
            key, _, value = raw.partition(":")
            current_key = key.strip()
            if current_key.startswith("Build-Depends"):
                for item in value.split(","):
                    deps.append(_clean_dep(item))
    return [d for d in deps if d]


def _clean_dep(item: str) -> str:
    item = item.strip()
    item = re.sub(r"\([^)]*\)", "", item).strip()
    item = item.split("|")[0].strip()
    return item


def _detect_build_system(root: Path) -> tuple[str, list[str]]:
    checks = [
        ("cmake", ["CMakeLists.txt"]),
        ("meson", ["meson.build"]),
        ("autotools", ["configure.ac", "configure.in", "Makefile.am"]),
        ("cargo", ["Cargo.toml"]),
        ("python", ["setup.py", "pyproject.toml"]),
        ("make", ["Makefile"]),
    ]
    for name, files in checks:
        present = [f for f in files if (root / f).exists()]
        if present:
            return name, present
    return "unknown", []


def _collect_apt_hints(text: str) -> list[str]:
    hints: list[str] = []
    for match in APT_HINT_RE.finditer(text):
        for token in re.split(r"[\\\s]+", match.group(1)):
            token = token.strip("`'\".,;:()")
            if token and not token.startswith("-") and re.search(r"[A-Za-z]", token):
                if token not in hints:
                    hints.append(token)
    return hints


def profile_repo(src: str | Path) -> RepoProfile:
    root = Path(src).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"源码目录不存在: {root}")

    build_system, build_files = _detect_build_system(root)
    cmake_files = _walk_files(root, {"CMakeLists.txt", "*.cmake"})
    if build_system == "cmake" and not cmake_files:
        cmake_files = [root / "CMakeLists.txt"]

    find_packages: list[FindPackage] = []
    options: list[dict] = []
    min_version: str | None = None
    scanned = 0
    total_bytes = 0

    for path in cmake_files:
        text = _read(path)
        scanned += 1
        total_bytes += len(text.encode("utf-8", errors="ignore"))
        rel = path.relative_to(root).as_posix()
        is_find_module = path.name.startswith("Find") and path.suffix == ".cmake"
        find_packages.extend(_find_packages_in(text, rel, is_find_module=is_find_module))
        for match in OPTION_RE.finditer(text):
            options.append(
                {"name": match.group(1), "description": match.group(2), "default": match.group(3), "file": rel}
            )
        if min_version is None:
            found = MIN_VERSION_RE.search(text)
            if found:
                min_version = found.group(1)

    control = root / "debian" / "control"
    build_depends = _parse_debian_control(_read(control)) if control.exists() else []

    hints: list[str] = []
    for name in ("README.md", "README", "INSTALL.md", "INSTALL", "BUILDING.md"):
        candidate = root / name
        if candidate.exists():
            for token in _collect_apt_hints(_read(candidate)):
                if token not in hints:
                    hints.append(token)

    key_files = [p.relative_to(root).as_posix() for p in _walk_files(root, {"*.desktop"})][:20]
    for name in ("CMakeLists.txt", "debian/control", "README.md", "INSTALL.md"):
        if (root / name).exists() and name not in key_files:
            key_files.append(name)

    dedup: dict[tuple[str, str | None, bool, str], FindPackage] = {}
    for dep in find_packages:
        dedup.setdefault((dep.name, dep.version, dep.required, dep.kind), dep)

    return RepoProfile(
        root=str(root),
        build_system=build_system,
        build_system_files=build_files,
        cmake_min_version=min_version,
        find_packages=sorted(dedup.values(), key=lambda d: (not d.required, d.name.lower())),
        cmake_options=options,
        debian_build_depends=sorted(set(build_depends)),
        apt_hints=sorted(set(hints)),
        key_files=key_files,
        stats={
            "cmake_files_scanned": scanned,
            "cmake_bytes": total_bytes,
            "find_package_total": len(dedup),
            "required_total": sum(1 for d in dedup.values() if d.required),
        },
    )


def dump_profile(profile: RepoProfile, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
