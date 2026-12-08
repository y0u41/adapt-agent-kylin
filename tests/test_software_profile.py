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
