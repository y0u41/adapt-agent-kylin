"""软件画像：把产物与源码事实整理成可供用例生成使用的结构化画像。

复赛 M1 以静态解析为主：
- 元数据：CMake project / AppStream / .desktop；
- 功能入口：.desktop 主入口与 Desktop Actions；
- 界面结构：59 个 .ui 文件的窗口/对话框/菜单/动作 + MainWindow.cpp 的菜单动作；
- 运行时：ldd → dpkg 包映射，记录缺失库；
- 构建特性：plan.json 的启用/禁用项。

明确标注 `ui.source = "static"`，不把静态推断写成运行时实测。
"""

from __future__ import annotations

import configparser
import html
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from .files import read_text
from .packager import detect_package_name, detect_version
from .runner import run_capture as _run
from .runner import which

_read = read_text

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

UI_LIMIT = 300
ACTION_LIMIT = 200


def parse_desktop(path: str | Path) -> dict:
    p = Path(path)
    parser = configparser.RawConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[method-assign,assignment]  # 保留 Name/Exec 等大小写
    text = _read(p)
    # configparser 不接受没有值的键；desktop 文件一般都有值
    try:
        parser.read_string(text)
    except configparser.Error:
        return {"file": str(p), "error": "parse_failed"}
    entry = dict(parser["Desktop Entry"]) if parser.has_section("Desktop Entry") else {}
    actions = []
    for section in parser.sections():
        if section.startswith("Desktop Action "):
            actions.append({"id": section[len("Desktop Action "):], **dict(parser[section])})
    return {
        "file": str(p),
        "entry": entry,
        "actions": actions,
    }


def _regex_first(text: str, tag: str) -> str:
    match = re.search(r"<%s(?:\s[^>]*)?>(.*?)</%s>" % (tag, tag), text, re.S | re.I)
    if not match:
        return ""
    value = re.sub(r"<[^>]+>", " ", match.group(1))
    return html.unescape(" ".join(value.split()))


def _parse_appdata_regex(text: str, path: Path) -> dict:
    """上游 appdata 偶有畸形闭合标签（KeePassXC 2.7.4 的 </description 就缺 >），
    这里用保守正则提取关键字段，保证 license/homepage 不丢。"""
    urls: dict[str, str] = {}
    homepage = re.search(
        r'<url\s+type="homepage"[^>]*>(.*?)</url>', text, re.S | re.I
    )
    if homepage:
        urls["homepage"] = html.unescape(homepage.group(1).strip())
    categories = [
        html.unescape(" ".join(re.sub(r"<[^>]+>", " ", c).split()))
        for c in re.findall(r"<category[^>]*>(.*?)</category>", text, re.S | re.I)
    ]
    return {
        "file": str(path),
        "parse_fallback": "regex",
        "id": _regex_first(text, "id"),
        "name": _regex_first(text, "name"),
        "summary": _regex_first(text, "summary"),
        "description": _regex_first(text, "description"),
        "project_license": _regex_first(text, "project_license"),
        "metadata_license": _regex_first(text, "metadata_license"),
        "developer_name": _regex_first(text, "developer_name"),
        "urls": urls,
        "categories": [c for c in categories if c],
    }


def parse_appdata(path: str | Path) -> dict:
    p = Path(path)
    text = _read(p)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return _parse_appdata_regex(text, p)

    def text_of(tag: str) -> str:
        for node in root.findall(tag):
            if node.get(XML_LANG) in (None, "C", "en", "en_US"):
                return "".join(node.itertext()).strip()
        return ""

    urls = {}
    for node in root.findall("url"):
        urls[node.get("type", "")] = (node.text or "").strip()
    categories = [c.text.strip() for c in root.findall("categories/category") if c.text]
    return {
        "file": str(p),
        "id": text_of("id"),
        "name": text_of("name"),
        "summary": text_of("summary"),
        "description": " ".join(text_of("description").split()),
        "project_license": text_of("project_license"),
        "metadata_license": text_of("metadata_license"),
        "developer_name": text_of("developer_name"),
        "urls": urls,
        "categories": categories,
    }


def _property_text(widget: ET.Element, prop: str) -> str:
    for node in widget.findall("property"):
        if node.get("name") == prop:
            for child in node:
                if child.tag in {"string", "cstring"} and child.text:
                    return child.text.strip()
    return ""


def parse_ui(path: str | Path) -> dict:
    p = Path(path)
    try:
        root = ET.fromstring(_read(p))
    except ET.ParseError:
        return {"file": str(p), "error": "parse_failed"}

    widget_classes: list[str] = []
    windows: list[dict] = []
    menus: list[dict] = []
    actions: list[dict] = []
    for widget in root.iter("widget"):
        cls = widget.get("class", "")
        name = widget.get("name", "")
        widget_classes.append(cls)
        if cls in {"QMainWindow", "QDialog", "QWizard"}:
            windows.append(
                {
                    "class": cls,
                    "name": name,
                    "title": _property_text(widget, "windowTitle"),
                }
            )
        if cls == "QMenu":
            menus.append(
                {
                    "name": name,
                    "title": _property_text(widget, "title"),
                }
            )
    for action in root.iter("action"):
        actions.append(
            {
                "name": action.get("name", ""),
                "text": _property_text(action, "text"),
            }
        )
    counts: dict[str, int] = {}
    for cls in widget_classes:
        if cls:
            counts[cls] = counts.get(cls, 0) + 1
    return {
        "file": str(p),
        "ui_class": (root.findtext("class") or "").strip(),
        "windows": windows,
        "menus": menus,
        "actions": actions,
        "widget_classes": counts,
    }


def parse_source_actions(src: Path) -> dict:
    """从 MainWindow.cpp 抽取菜单/动作/窗口标题（静态、保守）。"""
    path = src / "src" / "gui" / "MainWindow.cpp"
    text = _read(path)
    if not text:
        return {"file": str(path), "menus": [], "actions": [], "window_titles": []}

    def clean(value: str) -> str:
        value = re.sub(r"^(tr|QStringLiteral|QCoreApplication::translate)\s*\((.*)\)$", r"\2", value.strip())
        value = value.strip().strip('"').strip("'")
        return value.replace("&", "").strip()

    menus = [clean(x) for x in re.findall(r"addMenu\s*\(([^)]*)\)", text)]
    actions = [clean(x) for x in re.findall(r"(?:addAction|new QAction)\s*\(([^,)]*)", text)]
    titles = [clean(x) for x in re.findall(r"setWindowTitle\s*\(([^)]*)\)", text)]
    return {
        "file": str(path),
        "menus": [m for m in dict.fromkeys(menus) if m][:ACTION_LIMIT],
        "actions": [a for a in dict.fromkeys(actions) if a][:ACTION_LIMIT],
        "window_titles": [t for t in dict.fromkeys(titles) if t][:50],
    }


def _readelf_needed(binary: Path) -> list[str]:
    """ldd 返回空/失败时，用 readelf/objdump 读 NEEDED 列表。"""
    for tool in ("readelf", "objdump"):
        if which(tool) is None:
            continue
        cmd = [tool, "-d" if tool == "readelf" else "-p", str(binary)]
        code, out, _ = _run(cmd)
        if code != 0:
            continue
        needed = []
        for line in out.splitlines():
            match = re.search(r"\bNEEDED\b\s+(\S+)", line)
            if match:
                needed.append(match.group(1))
        if needed:
            return needed
    return []


def runtime_deps(binary: str | Path) -> dict:
    binary = Path(binary)
    if not binary.exists():
        return {"binary": str(binary), "libraries": [], "needed": [], "missing": [], "packages": []}
    if which("ldd") is None:
        needed = _readelf_needed(binary)
        return {
            "binary": str(binary),
            "libraries": [],
            "needed": needed,
            "missing": [],
            "packages": [],
            "ldd_error": "ldd 不可用",
        }
    code, out, err = _run(["ldd", str(binary)], timeout=120)
    if code != 0:
        # 曾在 VM 上遇到 ldd 偶发返回「不是动态可执行文件」（同一二进制前后两次结果不同），
        # 重试一次；真正的非动态文件仍会失败并走 readelf 回退。
        time.sleep(0.2)
        code, out, err = _run(["ldd", str(binary)], timeout=120)
    libs: list[dict] = []
    missing: list[str] = []
    packages: set[str] = set()
    if code == 0:
        for line in out.splitlines():
            if "=>" in line:
                left, right = line.split("=>", 1)
                target = right.strip().split(" ")[0]
                lib = left.strip()
            elif line.strip().startswith("/"):
                target = line.strip().split(" ")[0]
                lib = Path(target).name
            else:
                continue
            if target == "not" or "not found" in line:
                missing.append(lib)
                continue
            item = {"library": lib, "path": target, "package": "", "version": ""}
            if target and Path(target).exists():
                c, o, _ = _run(["dpkg", "-S", target])
                if c == 0 and o:
                    pkg = o.split(":", 1)[0].strip()
                    item["package"] = pkg
                    packages.add(pkg)
                    c2, o2, _ = _run(["dpkg-query", "-W", "-f=${Version}", pkg])
                    if c2 == 0:
                        item["version"] = o2.strip()
            libs.append(item)
    needed = [item["library"] for item in libs] or _readelf_needed(binary)
    return {
        "binary": str(binary),
        "libraries": libs,
        "needed": needed,
        "missing": missing,
        "packages": sorted(packages),
        "ldd_exit": code,
        "ldd_error": (err or "").strip()[:300],
    }


LICENSE_FILE_NAMES = ("LICENSE", "LICENCE", "COPYING", "COPYRIGHT", "NOTICE")

# 只在证据文本命中时给出 SPDX 名称；不靠文件名猜。
LICENSE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Apache-2.0", ("Apache License", "Version 2.0")),
    ("GPL-3.0", ("GNU GENERAL PUBLIC LICENSE", "Version 3")),
    ("LGPL-2.1", ("GNU LESSER GENERAL PUBLIC LICENSE", "Version 2.1")),
    ("GPL-2.0", ("GNU GENERAL PUBLIC LICENSE", "Version 2")),
    ("GPL-2.0", ("GPLv2",)),
    ("MIT", ("Permission is hereby granted, free of charge",)),
    ("Zlib", ("This software is provided 'as-is'",)),
    ("BSD-3-Clause", ("Redistribution and use in source and binary forms", "Neither the name")),
    ("BSD-2-Clause", ("Redistribution and use in source and binary forms",)),
    ("BSD-2-Clause", ("BSD 2-Clause",)),
    ("BSD-3-Clause", ("BSD 3-Clause",)),
)


def detect_license_from_text(text: str) -> str:
    """按许可证正文里的固定措辞识别；多个命中用 AND 连接（双许可仓库很常见）。"""
    found: list[str] = []
    for name, needles in LICENSE_HINTS:
        if all(needle in text for needle in needles) and name not in found:
            found.append(name)
    # BSD-3 的正文同时满足 BSD-2 的措辞，只保留更具体的那个。
    if "BSD-3-Clause" in found and "BSD-2-Clause" in found:
        found.remove("BSD-2-Clause")
    return " AND ".join(found)


def _license_files(src: Path) -> list[Path]:
    files: list[Path] = []
    for name in LICENSE_FILE_NAMES:
        files.extend(sorted(src.glob(name)))
        files.extend(sorted(src.glob(name + ".*")))
    return files[:4]


def _first_paragraph(path: Path, limit: int = 240) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    for block in re.split(r"\n\s*\n", text):
        line = " ".join(part.strip(" =#*-\t") for part in block.splitlines()).strip()
        if len(line) < 20:
            continue
        if re.match(r"^(Copyright|Copyright notice|Permission)", line, re.I):
            continue
        return line[:limit]
    return ""


def _add_license(licenses: list[str], value: str) -> None:
    for part in value.split(" AND "):
        part = part.strip()
        if part and part not in licenses:
            licenses.append(part)


def _pc_metadata(src: Path, meta: dict, licenses: list[str], sources: list[str]) -> None:
    """从 pkg-config 文件取摘要、主页与许可证。"""
    pc_files: list[Path] = []
    for pattern in ("*.pc.in", "*.pc"):
        pc_files.extend(sorted(src.rglob(pattern)))
    pc_files.sort(key=lambda path: (len(path.relative_to(src).parts), path.as_posix()))
    for path in pc_files[:6]:
        text = _read(path)
        rel = path.relative_to(src).as_posix()
        if not meta["summary"]:
            m = re.search(r"(?im)^Description:\s*(.+?)\s*$", text)
            if m:
                meta["summary"] = m.group(1).strip()
                sources.append(rel)
        if not meta["homepage"]:
            m = re.search(r"(?im)^URL:\s*(\S+)", text)
            if m:
                meta["homepage"] = m.group(1).strip()
                sources.append(rel)
        m = re.search(r"(?im)^\s*[#;]\s*(.+?License.*)$", text)
        if m:
            detected = detect_license_from_text(m.group(1))
            if detected:
                _add_license(licenses, detected)
                sources.append(rel)


def _build_metadata(src: Path, meta: dict, licenses: list[str], sources: list[str]) -> None:
    """从 meson.build / configure.ac / CMakeLists.txt 取主页与许可证。"""
    meson_build = src / "meson.build"
    if meson_build.is_file():
        m = re.search(
            r"license\s*:\s*(?:\[([^\]]+)\]|'([^']+)')", _read(meson_build), re.S
        )
        if m:
            raw = m.group(1) or m.group(2) or ""
            values = re.findall(r"'([^']+)'", raw) or [raw.strip()]
            for value in values:
                if value:
                    _add_license(licenses, value)
                    sources.append("meson.build")

    configure_ac = src / "configure.ac"
    if configure_ac.is_file():
        text = _read(configure_ac)
        if not meta["homepage"]:
            m = re.search(
                r"AC_INIT\s*\(\s*\[?[^\]]*\]?\s*,\s*\[?[^\]]*\]?\s*,\s*\[?([^\]\s]+)",
                text,
            )
            if m and ("://" in m.group(1) or "@" in m.group(1)):
                meta["homepage"] = m.group(1).strip()
                sources.append("configure.ac")

    cmake = src / "CMakeLists.txt"
    if not meta["homepage"] and cmake.is_file():
        m = re.search(r"HOMEPAGE_URL\s*\"?([^\"\s)]+)", _read(cmake), re.I)
        if m:
            meta["homepage"] = m.group(1).strip()
            sources.append("CMakeLists.txt")


def _readme_metadata(src: Path, meta: dict, licenses: list[str], sources: list[str]) -> None:
    """从 LICENSE 与 README 补齐许可证、摘要和主页；取不到就留空。"""
    for path in _license_files(src):
        detected = detect_license_from_text(_read(path)[:6000])
        if detected and detected not in licenses:
            _add_license(licenses, detected)
            sources.append(path.relative_to(src).as_posix())

    readme_text = ""
    readme_name = ""
    for name in ("README.md", "README.rst", "README", "README.txt"):
        path = src / name
        if path.is_file():
            readme_text = _read(path)
            readme_name = name
            break
    if not meta["summary"] and readme_text:
        text = _first_paragraph(src / readme_name)
        text = re.sub(r"`([^`]+)\s*<[^>]+>`_*", r"\1", text)
        if text:
            meta["summary"] = text
            sources.append(readme_name)
    if not meta["homepage"] and readme_text:
        m = re.search(r"(?is)home\s*page.{0,120}?(https?://[^\s<>`)]+)", readme_text)
        if m:
            meta["homepage"] = m.group(1).rstrip(").,;")
            sources.append(readme_name)


def _upstream_metadata(src: Path) -> dict:
    """无 GUI 项目也能有画像：从 pkg-config / 构建脚本 / LICENSE / README 取元数据。"""
    meta = {"summary": "", "homepage": "", "license": "", "vendor": "", "sources": []}
    sources: list[str] = []
    licenses: list[str] = []
    _pc_metadata(src, meta, licenses, sources)
    _build_metadata(src, meta, licenses, sources)
    _readme_metadata(src, meta, licenses, sources)

    # meson 里的 "BSD" 是宽泛写法，正文已给出具体条款时不再重复列出。
    for generic, variants in (
        ("BSD", ("BSD-2-Clause", "BSD-3-Clause")),
        ("GPL", ("GPL-2.0", "GPL-3.0")),
        ("LGPL", ("LGPL-2.1",)),
    ):
        if generic in licenses and any(variant in licenses for variant in variants):
            licenses.remove(generic)

    meta["license"] = " AND ".join(licenses)
    meta["sources"] = sorted(set(sources))
    return meta


def _find_library(stage: Path) -> Path | None:
    """库项目没有 usr/bin，用暂存树里的共享库做运行时依赖分析。"""
    for base in (stage / "usr/lib", stage / "usr/lib64"):
        if not base.exists():
            continue
        candidates = [p for p in sorted(base.rglob("*.so*")) if p.is_file() and not p.is_symlink()]
        if candidates:
            return candidates[0]
    return None


def _dir_size(stage: Path) -> tuple[int, int]:
    size = 0
    files = 0
    if not stage.exists():
        return 0, 0
    for path in stage.rglob("*"):
        if path.is_file():
            files += 1
            try:
                size += path.stat().st_size
            except OSError:
                continue
    return size // 1024, files


def _find_desktop(stage: Path, src: Path) -> Path | None:
    for base in (stage / "usr/share/applications", src / "share/linux"):
        if not base.exists():
            continue
        for path in sorted(base.glob("*.desktop")):
            return path
        for path in sorted(base.glob("*.desktop.in")):
            return path
    return None


def _find_appdata(stage: Path, src: Path) -> Path | None:
    for base in (stage / "usr/share/metainfo", stage / "usr/share/appdata", src / "share/linux"):
        if not base.exists():
            continue
        for path in sorted(base.glob("*.appdata.xml")):
            return path
        for path in sorted(base.glob("*.metainfo.xml")):
            return path
    return None


def _source_appdata(src: Path) -> dict:
    base = src / "share" / "linux"
    if not base.exists():
        return {}
    for path in sorted(base.glob("*.appdata.xml")):
        parsed = parse_appdata(path)
        if "error" not in parsed:
            return parsed
    return {}


def _desktop_and_appdata(src: Path, stage: Path, package: str) -> tuple[dict, dict, Path | None]:
    desktop_path = _find_desktop(stage, src)
    appdata_path = _find_appdata(stage, src)
    desktop = parse_desktop(desktop_path) if desktop_path else {}
    appdata = parse_appdata(appdata_path) if appdata_path else {}
    for key, value in _source_appdata(src).items():
        if key not in {"file", "error"} and not appdata.get(key):
            appdata[key] = value
    if desktop.get("entry"):
        entry = dict(desktop["entry"])
        for key, value in list(entry.items()):
            entry[key] = (
                value.replace("@APP_ICON_NAME@", package)
                .replace("@CMAKE_INSTALL_PREFIX@", "/usr")
                .replace("@CMAKE_INSTALL_BINDIR@", "bin")
            )
        desktop["entry"] = entry
    return desktop, appdata, desktop_path


def _ui_from(src: Path) -> tuple[list, list, list, list]:
    ui_files = sorted((src / "src").rglob("*.ui")) if (src / "src").exists() else []
    ui_entries = [parse_ui(path) for path in ui_files[:UI_LIMIT]]
    windows = [
        window for entry in ui_entries for window in entry.get("windows", [])
        if window.get("class") in {"QMainWindow", "QDialog", "QWizard"}
    ]
    actions = [
        action for entry in ui_entries for action in entry.get("actions", [])
        if action.get("text") or action.get("name")
    ]
    return ui_files, ui_entries, windows, actions


def _identity(src: Path, package: str, version: str, desktop: dict, appdata: dict,
              upstream: dict, desktop_path: Path | None) -> dict:
    entry = desktop.get("entry", {}) if desktop else {}
    app_id = appdata.get("id") or (desktop_path.stem if desktop_path else package)
    if app_id.endswith(".desktop"):
        app_id = app_id[: -len(".desktop")]
    return {
        "package": package,
        "id": app_id,
        "name": entry.get("Name") or appdata.get("name") or package,
        "generic_name": entry.get("GenericName", ""),
        "version": version,
        "vendor": appdata.get("developer_name", ""),
        "summary": appdata.get("summary") or entry.get("Comment", "") or upstream["summary"],
        "description": appdata.get("description", ""),
        "license": appdata.get("project_license", "") or upstream["license"],
        "homepage": (appdata.get("urls", {}) or {}).get("homepage")
        or entry.get("X-AppStream-Ignore", "")
        or upstream["homepage"],
        "categories": entry.get("Categories", ""),
        "mimetypes": entry.get("MimeType", ""),
    }


def build_software_profile(
    src: str | Path,
    stage: str | Path,
    artifact_report,
    plan: dict,
    env: dict | None = None,
    binary_version: str = "",
) -> dict:
    src = Path(src)
    stage = Path(stage)
    env = env or {}
    artifacts = artifact_report.to_dict() if hasattr(artifact_report, "to_dict") else artifact_report
    package = detect_package_name(src)
    version = detect_version(src)
    desktop, appdata, desktop_path = _desktop_and_appdata(src, stage, package)

    binaries = [i for i in artifacts.get("items", []) if i.get("kind") == "binaries"]
    libraries = [i for i in artifacts.get("items", []) if i.get("kind") == "libraries"]
    main_binary = artifacts.get("main_binary") or (binaries[0]["path"] if binaries else "")
    main_binary_abs = stage / main_binary if main_binary else None
    runtime_target = main_binary_abs if main_binary_abs else _find_library(stage)
    runtime = (
        runtime_deps(runtime_target)
        if runtime_target
        else {"libraries": [], "needed": [], "missing": [], "packages": []}
    )
    if runtime_target and not main_binary:
        runtime["kind"] = "library"

    ui_files, ui_entries, windows, actions = _ui_from(src)
    source_actions = parse_source_actions(src)
    upstream = _upstream_metadata(src)
    size_kb, file_count = _dir_size(stage)
    identity = _identity(src, package, version, desktop, appdata, upstream, desktop_path)
    profile = {
        "schema_version": 1,
        "identity": identity,
        "desktop": desktop,
        "appdata": appdata,
        "binaries": [
            {
                "path": item["path"],
                "size": item.get("size", 0),
                "sha256": item.get("sha256", ""),
                "version_output": binary_version if item["path"] == main_binary else "",
            }
            for item in binaries
        ],
        "libraries": libraries,
        "runtime": runtime,
        "install": {"size_kb": size_kb, "files": file_count, "root": str(stage)},
        "upstream": {"sources": upstream["sources"], "vendor": upstream["vendor"]},
        "ui": {
            "source": "static",
            "files_scanned": len(ui_entries),
            "windows": windows[:UI_LIMIT],
            "menus": [m for e in ui_entries for m in e.get("menus", [])][:UI_LIMIT],
            "actions": actions[:ACTION_LIMIT],
            "widget_classes": _merge_counts([e.get("widget_classes", {}) for e in ui_entries]),
            "main_window_actions": source_actions,
            "note": "静态解析 .ui 与源码，未启动 GUI；运行时控件树留作增强项",
        },
        "features": {
            "feature_mode": plan.get("feature_mode", ""),
            "enabled": plan.get("enabled_features", []),
            "disabled": plan.get("disabled_features", []),
            "cmake_args": plan.get("cmake_args", []),
        },
        "environment": {
            "os_release": env.get("os_release", ""),
            "kernel": env.get("kernel", ""),
            "qt": env.get("pkg_config", {}).get("Qt5Core", ""),
        },
        "files": _top_level(stage),
        "evidence": {
            "repo_profile": "repo-profile.json",
            "artifacts": "artifacts.json",
            "ui_files": [str(path.relative_to(src)).replace("\\", "/") for path in ui_files[:20]],
        },
    }
    profile["completeness"] = profile_completeness(profile)
    profile["completeness_v2"] = profile_completeness_v2(profile)
    return profile


def _merge_counts(dicts: list[dict]) -> dict:
    out: dict[str, int] = {}
    for d in dicts:
        for key, value in d.items():
            out[key] = out.get(key, 0) + value
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def _top_level(stage: Path) -> list[str]:
    root = stage / "usr"
    if not root.exists():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def profile_completeness(profile: dict) -> dict:
    identity = profile.get("identity", {})
    desktop = profile.get("desktop", {})
    entry = desktop.get("entry", {}) if desktop else {}
    binaries = profile.get("binaries", [])
    runtime = profile.get("runtime", {})
    ui = profile.get("ui", {})
    features = profile.get("features", {})
    checks = [
        ("identity.name", bool(identity.get("name"))),
        ("identity.version", bool(identity.get("version"))),
        ("identity.summary", bool(identity.get("summary"))),
        ("identity.license", bool(identity.get("license"))),
        ("identity.homepage", bool(identity.get("homepage"))),
        ("desktop.file", bool(desktop.get("file"))),
        ("desktop.exec", bool(entry.get("Exec"))),
        ("desktop.icon", bool(entry.get("Icon"))),
        ("desktop.categories", bool(entry.get("Categories"))),
        ("binary.main", bool(binaries)),
        ("binary.sha256", any(b.get("sha256") for b in binaries)),
        ("runtime.deps", bool(runtime.get("libraries")) or bool(runtime.get("needed"))),
        ("ui.windows", bool(ui.get("windows"))),
        ("ui.actions", bool(ui.get("actions")) or bool(ui.get("main_window_actions", {}).get("actions"))),
        ("features", bool(features.get("cmake_args"))),
    ]
    items = [{"name": name, "ok": ok} for name, ok in checks]
    passed = sum(1 for i in items if i["ok"])
    return {
        "score": round(passed / len(items), 3) if items else 0.0,
        "passed": passed,
        "total": len(items),
        "items": items,
    }


CORE_FIELDS = (
    "name",
    "id",
    "version",
    "vendor",
    "license",
    "homepage",
    "binary",
    "runtime_deps",
    "installed_size",
    "desktop",
)
GUI_FIELDS = ("icon", "categories", "appdata", "interface", "startup")


def profile_completeness_v2(profile: dict) -> dict:
    """core/GUI 分组计分：CLI 项目的 desktop 与 GUI 字段记 N/A。"""
    identity = profile.get("identity", {})
    desktop = profile.get("desktop", {})
    entry = desktop.get("entry", {}) if desktop else {}
    ui = profile.get("ui", {})
    runtime = profile.get("runtime", {})
    binaries = profile.get("binaries", [])
    libraries = profile.get("libraries", [])
    install = profile.get("install", {})
    gui = bool(desktop.get("file")) or bool(ui.get("windows"))

    core_values = {
        "name": bool(identity.get("name")),
        "id": bool(identity.get("id")),
        "version": bool(identity.get("version")),
        "vendor": bool(identity.get("vendor")),
        "license": bool(identity.get("license")),
        "homepage": bool(identity.get("homepage")),
        "binary": bool(binaries) or bool(libraries),
        "runtime_deps": bool(runtime.get("libraries")) or bool(runtime.get("needed")),
        "installed_size": bool(install.get("size_kb")),
        "desktop": bool(desktop.get("file")),
    }
    gui_values = {
        "icon": bool(entry.get("Icon")),
        "categories": bool(entry.get("Categories")),
        "appdata": bool(profile.get("appdata", {}).get("file")),
        "interface": bool(ui.get("windows")),
        "startup": bool(entry.get("Exec")),
    }

    items = []
    for name in CORE_FIELDS:
        applicable = gui or name != "desktop"
        items.append(
            {
                "name": "core.%s" % name,
                "group": "core",
                "ok": core_values.get(name, False),
                "applicable": applicable,
            }
        )
    for name in GUI_FIELDS:
        items.append(
            {
                "name": "gui.%s" % name,
                "group": "gui",
                "ok": gui_values.get(name, False),
                "applicable": gui,
            }
        )

    def tally(group: str) -> tuple[int, int]:
        rows = [i for i in items if i["group"] == group and i["applicable"]]
        return sum(1 for i in rows if i["ok"]), len(rows)

    core_passed, core_total = tally("core")
    gui_passed, gui_total = tally("gui")
    passed = core_passed + gui_passed
    total = core_total + gui_total
    return {
        "kind": "gui" if gui else "cli",
        "score": round(passed / total, 3) if total else 0.0,
        "passed": passed,
        "total": total,
        "core": {"passed": core_passed, "total": core_total},
        "gui": {
            "applicable": gui,
            "passed": gui_passed,
            "total": gui_total,
        },
        "items": items,
    }


def dump_software_profile(profile: dict, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
