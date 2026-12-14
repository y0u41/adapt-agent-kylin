"""依赖求解的可观测性与完整性：发布轮曾产出缺 8 个直接依赖包的 .deb。"""

from types import SimpleNamespace

import pytest

from adapt_agent import packager


def _binary(tmp_path, name="app"):
    path = tmp_path / "stage" / "usr" / "bin" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x7fELF")
    return path


class Responses:
    def __init__(self, **per_tool):
        self.per_tool = {key: list(value) for key, value in per_tool.items()}
        self.calls = []

    def __call__(self, cmd, cwd=None):
        self.calls.append(cmd)
        tool = cmd[0]
        if tool not in self.per_tool or not self.per_tool[tool]:
            return 0, "", ""
        return self.per_tool[tool].pop(0)


def test_shlibdeps_result_is_logged_and_accepted(tmp_path, monkeypatch):
    _binary(tmp_path)
    libc = tmp_path / "libc.so.6"
    libc.write_bytes(b"")
    responses = Responses(
        **{
            "dpkg-shlibdeps": [
                (0, "shlibs:Depends=libc6 (>= 2.29), libqt5core5a (>= 5.12)\n", ""),
            ],
            "readelf": [(0, "(NEEDED) Shared library: [libc.so.6]\n", "")],
            "ldd": [(0, "\tlibc.so.6 => %s (0x1)\n" % libc, "")],
            "dpkg": [(0, "libc6:amd64: %s\n" % libc, "")],
        }
    )
    monkeypatch.setattr(packager, "_run_capture", responses)
    monkeypatch.setattr(packager, "which", lambda name: "/usr/bin/%s" % name)

    result = packager.resolve_depends(
        tmp_path / "stage", "usr/bin/app", "demo", log_dir=tmp_path
    )

    assert result.method == "shlibdeps"
    assert result.problems == []
    assert result.depends == ["libc6 (>= 2.29)", "libqt5core5a (>= 5.12)"]
    text = open(result.log, encoding="utf-8").read()
    assert "# cmd: dpkg-shlibdeps" in text
    assert "# exit: 0" in text
    assert "# NEEDED: libc.so.6" in text


def test_fallback_is_recorded_and_can_pass_when_complete(tmp_path, monkeypatch):
    _binary(tmp_path)
    libc = tmp_path / "libc.so.6"
    libc.write_bytes(b"")
    ldd_text = "\tlibc.so.6 => %s (0x1)\n" % libc
    responses = Responses(
        **{
            "dpkg-shlibdeps": [(1, "", "no dependency information")],
            "ldd": [(0, ldd_text, ""), (0, ldd_text, "")],
            "readelf": [(0, "(NEEDED) Shared library: [libc.so.6]\n", "")],
            "dpkg": [
                (0, "libc6:amd64: %s\n" % libc, ""),
                (0, "libc6:amd64: %s\n" % libc, ""),
            ],
        }
    )
    monkeypatch.setattr(packager, "_run_capture", responses)
    monkeypatch.setattr(packager, "which", lambda name: "/usr/bin/%s" % name)

    result = packager.resolve_depends(
        tmp_path / "stage", "usr/bin/app", "demo", log_dir=tmp_path
    )

    assert result.method == "ldd"
    assert result.depends == ["libc6"]
    assert result.problems == []
    assert result.notes
    assert "# fallback: dpkg-shlibdeps 失败" in open(result.log, encoding="utf-8").read()


def test_incomplete_fallback_is_rejected(tmp_path, monkeypatch):
    """发布轮事故：ldd 只列出 libc，NEEDED 里还有 Qt5。必须报错而不是产出半成品包。"""
    _binary(tmp_path)
    libc = tmp_path / "libc.so.6"
    libc.write_bytes(b"")
    responses = Responses(
        **{
            "dpkg-shlibdeps": [(1, "", "no dependency information")],
            "ldd": [
                (0, "\tlibc.so.6 => %s (0x1)\n" % libc, ""),
                (0, "\tlibc.so.6 => %s (0x1)\n" % libc, ""),
            ],
            "readelf": [
                (
                    0,
                    "(NEEDED) Shared library: [libc.so.6]\n"
                    "(NEEDED) Shared library: [libQt5Core.so.5]\n",
                    "",
                )
            ],
            "dpkg": [
                (0, "libc6:amd64: %s\n" % libc, ""),
                (0, "libc6:amd64: %s\n" % libc, ""),
            ],
        }
    )
    monkeypatch.setattr(packager, "_run_capture", responses)
    monkeypatch.setattr(packager, "which", lambda name: "/usr/bin/%s" % name)

    result = packager.resolve_depends(
        tmp_path / "stage", "usr/bin/app", "demo", log_dir=tmp_path
    )

    assert any("libQt5Core.so.5" in p for p in result.problems)
    assert result.depends == ["libc6"]


def test_shlibdeps_missing_a_direct_package_is_rejected(tmp_path, monkeypatch):
    _binary(tmp_path)
    qt = tmp_path / "libQt5Core.so.5"
    qt.write_bytes(b"")
    responses = Responses(
        **{
            "dpkg-shlibdeps": [(0, "shlibs:Depends=libc6 (>= 2.29)\n", "")],
            "readelf": [(0, "(NEEDED) Shared library: [libQt5Core.so.5]\n", "")],
            "ldd": [(0, "\tlibQt5Core.so.5 => %s (0x1)\n" % qt, "")],
            "dpkg": [(0, "libqt5core5a:amd64: %s\n" % qt, "")],
        }
    )
    monkeypatch.setattr(packager, "_run_capture", responses)
    monkeypatch.setattr(packager, "which", lambda name: "/usr/bin/%s" % name)

    result = packager.resolve_depends(
        tmp_path / "stage", "usr/bin/app", "demo", log_dir=tmp_path
    )

    assert any("libqt5core5a" in p for p in result.problems)


def test_package_phase_refuses_incomplete_depends(tmp_path, monkeypatch):
    from adapt_agent.pipeline import AdaptOptions, AdaptPipeline

    src = tmp_path / "src"
    src.mkdir()
    (src / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    pipe = AdaptPipeline(AdaptOptions(src=str(src), out=str(tmp_path / "out")))
    (pipe.out / "stage").mkdir(parents=True)
    monkeypatch.setattr(
        "adapt_agent.pipeline.resolve_depends",
        lambda *args, **kwargs: SimpleNamespace(
            depends=["libc6"],
            method="ldd",
            log="logs/package-deps.log",
            problems=["直接依赖 libQt5Core.so.5 无法解析为文件"],
        ),
    )

    with pytest.raises(RuntimeError, match="依赖求解不完整"):
        pipe.package()

    state = pipe.state
    assert state["phases"]["package"]["status"] == "fail"
    assert state["deb"]["depends_problems"]


def test_missing_needed_tools_is_reported(tmp_path, monkeypatch):
    """readelf/objdump 都不可用时必须报错，不能把空 NEEDED 当成"校验通过"。"""
    _binary(tmp_path)
    responses = Responses(
        **{
            "dpkg-shlibdeps": [(0, "shlibs:Depends=libc6\n", "")],
            "readelf": [(1, "", "missing")],
            "objdump": [(1, "", "missing")],
        }
    )
    monkeypatch.setattr(packager, "_run_capture", responses)
    monkeypatch.setattr(
        packager, "which", lambda name: None if name in {"readelf", "objdump"} else "/usr/bin/%s" % name
    )

    result = packager.resolve_depends(
        tmp_path / "stage", "usr/bin/app", "demo", log_dir=tmp_path
    )

    assert any("readelf/objdump" in problem for problem in result.problems)


def test_no_binary_skips_solver(tmp_path, monkeypatch):
    monkeypatch.setattr(
        packager, "_run_capture", lambda cmd, cwd=None: pytest.fail("不应执行外部命令")
    )

    result = packager.resolve_depends(tmp_path / "stage", "", "demo", log_dir=tmp_path)

    assert result.method == "none"
    assert result.depends == []
    assert result.problems == []
