from pathlib import Path

from adapt_agent.profiler import profile_repo

CMAKE = """\
cmake_minimum_required(VERSION 3.16)
project(demo LANGUAGES CXX)

find_package(Qt5 5.15 REQUIRED COMPONENTS Core Widgets)
find_package(ZLIB REQUIRED)
find_package(Asciidoctor)

if(WITH_XC_KEESHARE)
    find_package(QuaZip)
endif()

option(WITH_XC_AUTOTYPE "Enable auto-type" ON)
option(WITH_XC_BROWSER "Enable browser integration" OFF)
"""

CONTROL = """\
Source: demo
Section: utils
Build-Depends: debhelper-compat (= 13),
               qtbase5-dev,
               libargon2-dev (>= 0~20171227),
               libgcrypt20-dev
Standards-Version: 4.5.0
"""


def make_repo(tmp_path: Path) -> Path:
    (tmp_path / "CMakeLists.txt").write_text(CMAKE, encoding="utf-8")
    (tmp_path / "debian").mkdir()
    (tmp_path / "debian" / "control").write_text(CONTROL, encoding="utf-8")
    (tmp_path / "README.md").write_text("Installing:\n\n    sudo apt install qtbase5-dev ninja-build\n", encoding="utf-8")
    return tmp_path


def test_detect_build_system_and_min_version(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    assert profile.build_system == "cmake"
    assert profile.cmake_min_version == "3.16"


def test_required_and_version(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    by_name = {d.name: d for d in profile.find_packages}
    assert by_name["Qt5"].required is True
    assert by_name["Qt5"].version == "5.15"
    assert by_name["Qt5"].components == ["Core", "Widgets"]
    assert by_name["ZLIB"].required is True


def test_optional_dependency_is_guarded(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    quazip = next(d for d in profile.find_packages if d.name == "QuaZip")
    assert quazip.required is False
    assert quazip.guarded_by is not None
    assert "WITH_XC_KEESHARE" in quazip.guarded_by


def test_debian_build_depends_unfolded(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    deps = profile.debian_build_depends
    assert "qtbase5-dev" in deps
    assert "libargon2-dev" in deps
    assert "libgcrypt20-dev" in deps
    assert all("(" not in d for d in deps)


def test_options_and_apt_hints(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    option_names = {o["name"] for o in profile.cmake_options}
    assert {"WITH_XC_AUTOTYPE", "WITH_XC_BROWSER"} <= option_names
    assert "qtbase5-dev" in profile.apt_hints


def test_pkg_check_modules_and_find_library(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\n"
        "find_package(PkgConfig)\n"
        "pkg_check_modules(GCRYPT libgcrypt>=1.7 libargon2)\n"
        "find_library(ARGON2_LIBRARIES NAMES argon2)\n",
        encoding="utf-8",
    )
    profile = profile_repo(tmp_path)
    found = {(d.name, d.kind, d.version) for d in profile.find_packages}
    assert ("libgcrypt", "pkgconfig", "1.7") in found
    assert ("libargon2", "pkgconfig", None) in found
    assert ("argon2", "library", None) in found


def test_find_package_keywords_are_not_components(tmp_path):
    """COMPONENTS 后面的 HINTS/PATHS/变量占位不能被当成组件名。"""
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\n"
        "find_package(Qt5 COMPONENTS ${QT_COMPONENTS} DBus REQUIRED HINTS /usr/lib/x86_64-linux-gnu)\n",
        encoding="utf-8",
    )
    profile = profile_repo(tmp_path)
    qt = next(d for d in profile.find_packages if d.name == "Qt5")
    assert qt.components == ["DBus"]
