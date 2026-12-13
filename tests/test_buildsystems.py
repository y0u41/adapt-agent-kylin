from pathlib import Path

from adapt_agent.buildsystems import detect_build_system, get_adapter
from adapt_agent.buildsystems.base import BuildPaths
from adapt_agent.buildsystems.cmake import CmakeAdapter
from adapt_agent.runner import CommandResult


class FakeRunner:
    def __init__(self):
        self.calls = []

    def run(self, cmd, log_name, cwd=None, timeout=None, env=None):
        self.calls.append({"cmd": cmd, "log": log_name, "env": env})
        return CommandResult(
            cmd=cmd, cwd=str(cwd or ""), log=log_name, exit_code=0, duration_s=0.1
        )


def _paths(tmp_path: Path) -> BuildPaths:
    return BuildPaths(src=tmp_path / "src", build=tmp_path / "build", stage=tmp_path / "stage")


def test_detect_cmake(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    adapter = detect_build_system(tmp_path)
    assert adapter is not None
    assert adapter.name == "cmake"
    assert get_adapter("cmake") is adapter


def test_detect_unknown(tmp_path):
    assert detect_build_system(tmp_path) is None


def test_cmake_commands(tmp_path):
    paths = _paths(tmp_path)
    runner = FakeRunner()
    adapter = CmakeAdapter()

    adapter.configure(paths, ["-G", "Ninja"], runner)
    adapter.build(paths, runner, jobs=3)
    adapter.install(paths, runner)

    assert runner.calls[0]["cmd"] == [
        "cmake",
        "-S",
        str(paths.src),
        "-B",
        str(paths.build),
        "-DCMAKE_INSTALL_PREFIX=/usr",
        "-G",
        "Ninja",
    ]
    assert runner.calls[1]["cmd"] == [
        "cmake",
        "--build",
        str(paths.build),
        "--parallel",
        "3",
    ]
    assert runner.calls[2]["cmd"] == ["cmake", "--install", str(paths.build), "--prefix", "/usr"]
    assert runner.calls[2]["env"] == {"DESTDIR": str(paths.stage)}


def test_cmake_keeps_caller_install_prefix(tmp_path):
    paths = _paths(tmp_path)
    runner = FakeRunner()

    CmakeAdapter().configure(paths, ["-DCMAKE_INSTALL_PREFIX=/opt/demo"], runner)

    assert runner.calls[0]["cmd"].count("-DCMAKE_INSTALL_PREFIX=/opt/demo") == 1
    assert "-DCMAKE_INSTALL_PREFIX=/usr" not in runner.calls[0]["cmd"]


def test_detect_autotools_requires_generated_configure(tmp_path):
    """只有 configure.ac 的源码需要 autoreconf；工具明确不支持，不执行必然失败的 ./configure。"""
    from adapt_agent.buildsystems.autotools import AutotoolsAdapter

    (tmp_path / "configure.ac").write_text("AC_INIT([demo], [1.0])\n", encoding="utf-8")
    assert detect_build_system(tmp_path) is None

    (tmp_path / "configure").write_text("#!/bin/sh\n", encoding="utf-8")
    adapter = detect_build_system(tmp_path)
    assert adapter is not None
    assert adapter.name == "autotools"
    assert isinstance(adapter, AutotoolsAdapter)


def test_build_paths_fresh(tmp_path):
    paths = _paths(tmp_path)
    paths.build.mkdir(parents=True)
    paths.stage.mkdir(parents=True)
    (paths.build / "old.txt").write_text("x", encoding="utf-8")

    paths.ensure(fresh=True)

    assert paths.build.is_dir()
    assert not (paths.build / "old.txt").exists()


def test_detect_meson(tmp_path):
    (tmp_path / "meson.build").write_text("project('demo', 'c')\n", encoding="utf-8")
    adapter = detect_build_system(tmp_path)
    assert adapter is not None
    assert adapter.name == "meson"


def test_meson_commands(tmp_path):
    from adapt_agent.buildsystems.meson import MesonAdapter

    paths = _paths(tmp_path)
    runner = FakeRunner()
    adapter = MesonAdapter()

    adapter.configure(paths, ["-G", "Ninja", "--buildtype=release"], runner)
    adapter.build(paths, runner, jobs=5)
    adapter.install(paths, runner)

    assert runner.calls[0]["cmd"][:4] == ["meson", "setup", str(paths.build), str(paths.src)]
    assert "--buildtype=release" in runner.calls[0]["cmd"]
    assert "-G" not in runner.calls[0]["cmd"]
    assert runner.calls[1]["cmd"] == ["ninja", "-C", str(paths.build), "-j", "5"]
    assert runner.calls[2]["cmd"] == ["meson", "install", "-C", str(paths.build)]
    assert runner.calls[2]["env"]["DESTDIR"] == str(paths.stage)



def test_supported_names_covers_all_adapters():
    from adapt_agent.buildsystems import ADAPTERS, supported_names, supported_text

    names = supported_names()
    assert len(names) == len(ADAPTERS)
    assert "Meson" in names
    assert supported_text() == "/".join(names)


def test_detect_make_only_project(tmp_path):
    (tmp_path / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    adapter = detect_build_system(tmp_path)
    assert adapter is not None
    assert adapter.name == "make"


def test_cmake_wins_over_makefile(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    (tmp_path / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    adapter = detect_build_system(tmp_path)
    assert adapter is not None
    assert adapter.name == "cmake"


def test_make_commands_run_in_source_tree(tmp_path):
    from adapt_agent.buildsystems.make import MakeAdapter

    paths = _paths(tmp_path)
    runner = FakeRunner()
    adapter = MakeAdapter()

    adapter.configure(paths, [], runner)
    adapter.build(paths, runner, jobs=3)
    adapter.install(paths, runner)

    assert runner.calls[0]["cmd"] == ["make", "--version"]
    assert runner.calls[1]["cmd"] == ["make", "-j", "3"]
    assert runner.calls[2]["cmd"] == [
        "make",
        "install",
        "DESTDIR=%s" % paths.stage,
        "PREFIX=/usr",
        "prefix=/usr",
    ]


def test_make_adapter_uses_src_as_cwd(tmp_path):
    from adapt_agent.buildsystems.make import MakeAdapter

    class CwdRunner:
        def __init__(self):
            self.calls = []

        def run(self, cmd, log, cwd=None, timeout=None, env=None):
            self.calls.append({"cmd": cmd, "cwd": cwd})

    paths = _paths(tmp_path)
    runner = CwdRunner()
    adapter = MakeAdapter()
    adapter.build(paths, runner)
    adapter.install(paths, runner)

    assert all(call["cwd"] == paths.src for call in runner.calls)
