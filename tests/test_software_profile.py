from pathlib import Path

from adapt_agent.artifacts import collect_artifacts
from adapt_agent.software_profile import (
    build_software_profile,
    parse_appdata,
    parse_desktop,
    parse_ui,
    profile_completeness,
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_src(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    _write(src / "CMakeLists.txt", "project(Demo VERSION 1.2.3 LANGUAGES CXX)\n")
    _write(
        src / "share/linux/org.demo.Demo.desktop.in",
        "[Desktop Entry]\nName=Demo\nComment=A demo\nExec=demo %f\nIcon=@APP_ICON_NAME@\n"
        "Categories=Utility;Security;\nMimeType=application/x-demo;\n",
    )
    _write(
        src / "share/linux/org.demo.Demo.appdata.xml",
        '<component type="desktop-application">'
        "<id>org.demo.Demo.desktop</id><name>Demo</name>"
        "<summary>A demo application</summary>"
        "<project_license>GPL-3.0+</project_license>"
        "<developer_name>Demo Team</developer_name>"
        '<url type="homepage">https://example.org</url>'
        "<description><p>Demo description.</p></description>"
        "</component>",
    )
    _write(
        src / "src/gui/MainWindow.ui",
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<ui><class>MainWindow</class>"
        '<widget class="QMainWindow" name="MainWindow">'
        '<property name="windowTitle"><string>Demo</string></property>'
        '<widget class="QMenu" name="menuFile"><property name="title"><string>&amp;File</string></property></widget>'
        '<widget class="QWidget" name="centralWidget"/>'
        "</widget>"
        '<action name="actionOpen"><property name="text"><string>Open</string></property></action>'
        "</ui>",
    )
    _write(
        src / "src/gui/MainWindow.cpp",
        'void MainWindow::init() {\n'
        '  menuBar()->addMenu(tr("&File"));\n'
        '  setWindowTitle(tr("Demo"));\n'
        "}\n",
    )
    return src


def make_stage(tmp_path: Path) -> Path:
    stage = tmp_path / "stage"
    _write(stage / "usr/bin/demo", "")
    (stage / "usr/bin/demo").write_bytes(b"\x7fELF" + b"0" * 64)
    _write(
        stage / "usr/share/applications/org.demo.Demo.desktop",
        "[Desktop Entry]\nName=Demo\nComment=A demo\nExec=demo %f\nIcon=demo\n"
        "Categories=Utility;Security;\nMimeType=application/x-demo;\n",
    )
    _write(stage / "usr/share/icons/hicolor/256x256/apps/demo.png", "png")
    _write(stage / "usr/share/metainfo/org.demo.Demo.appdata.xml", "<component><id>org.demo.Demo.desktop</id></component>")
    return stage


def test_parse_desktop_and_ui(tmp_path):
    desktop = parse_desktop(make_src(tmp_path) / "share/linux/org.demo.Demo.desktop.in")
    assert desktop["entry"]["Name"] == "Demo"
    assert desktop["entry"]["Exec"] == "demo %f"

    ui = parse_ui(make_src(tmp_path) / "src/gui/MainWindow.ui")
    assert ui["ui_class"] == "MainWindow"
    assert any(w["class"] == "QMainWindow" for w in ui["windows"])
    assert any(a["text"] == "Open" for a in ui["actions"])


def test_parse_appdata_tolerates_malformed_tag(tmp_path):
    path = tmp_path / "demo.appdata.xml"
    _write(
        path,
        '<component type="desktop-application">'
        "<id>org.demo.Demo.desktop</id><name>Demo</name>"
        "<summary>A demo</summary>"
        "<project_license>GPL-3.0+</project_license>"
        '<url type="homepage">https://example.org</url>'
        "<description>Demo description.</description"
        '<release version="1.0"><description>old</description></release>'
        "</component>",
    )
    data = parse_appdata(path)
    assert data["parse_fallback"] == "regex"
    assert data["project_license"] == "GPL-3.0+"
    assert data["urls"]["homepage"] == "https://example.org"
    assert data["id"] == "org.demo.Demo.desktop"


def test_build_profile(tmp_path):
    src = make_src(tmp_path)
    stage = make_stage(tmp_path)
    artifacts = collect_artifacts(stage)
    plan = {
        "feature_mode": "minimal",
        "enabled_features": [],
        "disabled_features": [{"option": "WITH_XC_AUTOTYPE", "reason": "minimal"}],
        "cmake_args": ["-DWITH_TESTS=OFF"],
    }
    profile = build_software_profile(src, stage, artifacts, plan)
    assert profile["identity"]["name"] == "Demo"
    assert profile["identity"]["version"] == "1.2.3"
    assert profile["identity"]["license"] == "GPL-3.0+"
    assert profile["desktop"]["entry"]["Exec"].startswith("demo")
    assert profile["ui"]["windows"]
    assert profile["ui"]["main_window_actions"]["menus"]
    assert profile["completeness"]["total"] == 15
    assert profile["completeness"]["passed"] >= 8


def test_profile_completeness_flags_missing():
    result = profile_completeness({"identity": {"name": "x"}})
    assert result["total"] == 15
    assert result["passed"] == 1
    assert result["score"] < 0.2


def test_completeness_v2_cli_marks_desktop_na():
    from adapt_agent.software_profile import profile_completeness_v2

    profile = {
        "identity": {
            "name": "jq",
            "id": "jq",
            "version": "1.7.1",
            "vendor": "jqlang",
            "license": "MIT",
            "homepage": "https://jqlang.github.io/jq/",
        },
        "binaries": [{"sha256": "x"}],
        "runtime": {"libraries": [1, 2]},
        "install": {"size_kb": 100},
        "desktop": {},
        "ui": {},
        "appdata": {},
    }

    result = profile_completeness_v2(profile)

    assert result["kind"] == "cli"
    assert result["core"]["total"] == 9  # desktop 不适用
    assert result["core"]["passed"] == 9
    assert result["gui"]["applicable"] is False
    assert result["gui"]["total"] == 0
    items = {i["name"]: i for i in result["items"]}
    assert items["core.desktop"]["applicable"] is False


def test_completeness_v2_gui_counts_gui_fields():
    from adapt_agent.software_profile import profile_completeness_v2

    profile = {
        "identity": {"name": "app", "id": "app", "version": "1.0"},
        "binaries": [{"sha256": "x"}],
        "runtime": {"needed": ["libc.so.6"]},
        "install": {"size_kb": 10},
        "desktop": {"file": "app.desktop", "entry": {"Exec": "app", "Icon": "app", "Categories": "Utility"}},
        "ui": {"windows": [{"name": "main"}]},
        "appdata": {"file": "app.appdata.xml"},
    }

    result = profile_completeness_v2(profile)

    assert result["kind"] == "gui"
    assert result["gui"]["applicable"] is True
    assert result["gui"]["total"] == 5
    assert result["gui"]["passed"] == 5


def test_detect_license_from_text():
    from adapt_agent.software_profile import detect_license_from_text

    assert detect_license_from_text("Permission is hereby granted, free of charge") == "MIT"
    assert detect_license_from_text(
        "Redistribution and use in source and binary forms\nNeither the name"
    ) == "BSD-3-Clause"
    assert detect_license_from_text(
        "Redistribution and use in source and binary forms, with or without"
    ) == "BSD-2-Clause"
    assert detect_license_from_text("This software is provided 'as-is'") == "Zlib"
    assert detect_license_from_text("no license words here") == ""


def test_upstream_metadata_from_pkgconfig(tmp_path):
    from adapt_agent.software_profile import _upstream_metadata

    lib = tmp_path / "lib"
    lib.mkdir()
    (lib / "demo.pc.in").write_text(
        "Name: demo\n"
        "Description: extremely fast demo library\n"
        "URL: https://example.org/demo/\n"
        "Version: @VERSION@\n",
        encoding="utf-8",
    )

    meta = _upstream_metadata(tmp_path)

    assert meta["summary"] == "extremely fast demo library"
    assert meta["homepage"] == "https://example.org/demo/"
    assert "lib/demo.pc.in" in meta["sources"]


def test_upstream_metadata_from_meson_license(tmp_path):
    from adapt_agent.software_profile import _upstream_metadata

    (tmp_path / "meson.build").write_text(
        "project('demo', 'c', version: '1.0', license: 'BSD')\n", encoding="utf-8"
    )

    meta = _upstream_metadata(tmp_path)

    assert meta["license"] == "BSD"


def test_upstream_metadata_from_license_file(tmp_path):
    from adapt_agent.software_profile import _upstream_metadata

    (tmp_path / "COPYING").write_text(
        "GNU GENERAL PUBLIC LICENSE\nVersion 2, June 1991\n", encoding="utf-8"
    )

    meta = _upstream_metadata(tmp_path)

    assert meta["license"] == "GPL-2.0"
    assert "COPYING" in meta["sources"]


def test_completeness_v2_library_counts_as_binary():
    from adapt_agent.software_profile import profile_completeness_v2

    profile = {
        "identity": {
            "name": "zlib",
            "id": "zlib",
            "version": "1.3.1",
            "license": "Zlib",
            "homepage": "https://zlib.net/",
        },
        "binaries": [],
        "libraries": [{"path": "usr/lib/libz.so.1.3.1"}],
        "runtime": {"needed": ["libc.so.6"]},
        "install": {"size_kb": 300},
        "desktop": {},
        "ui": {},
        "appdata": {},
    }

    result = profile_completeness_v2(profile)

    items = {i["name"]: i for i in result["items"]}
    assert items["core.binary"]["ok"] is True
    assert items["core.installed_size"]["ok"] is True
    assert result["core"]["passed"] == 8


def test_runtime_deps_retries_ldd_once(tmp_path, monkeypatch):
    import adapt_agent.software_profile as sp

    binary = tmp_path / "app"
    binary.write_bytes(b"\x7fELF" + b"\x00" * 32)
    # 库路径必须真实存在：runtime_deps 只对存在的路径查询归属包。
    # 不能写 /lib/x86_64-linux-gnu/libc.so.6，它在 Linux 上存在、在 Windows 上不存在，
    # 会让同一个测试在两个平台上走不同的分支。
    libc = tmp_path / "libc.so.6"
    libc.write_bytes(b"")
    calls = []

    def fake_run(cmd, timeout=30):
        calls.append(cmd[0])
        if cmd[0] == "ldd":
            if calls.count("ldd") == 1:
                return 1, "", "不是动态可执行文件"
            return 0, "\tlinux-vdso.so.1 (0x00007ffd)\n\tlibc.so.6 => %s (0x00007f)\n" % libc, ""
        if cmd[:2] == ["dpkg", "-S"]:
            return 0, "libc6:amd64: %s\n" % libc, ""
        return 0, "2.31", ""

    monkeypatch.setattr(sp, "which", lambda name: "/usr/bin/%s" % name)
    monkeypatch.setattr(sp, "_run", fake_run)
    monkeypatch.setattr(sp.time, "sleep", lambda seconds: None)

    result = sp.runtime_deps(binary)

    assert calls.count("ldd") == 2  # 首次失败后只重试一次
    assert result["ldd_exit"] == 0
    assert result["needed"] == ["libc.so.6"]
    assert result["packages"] == ["libc6"]
    assert result["libraries"][0]["version"] == "2.31"
