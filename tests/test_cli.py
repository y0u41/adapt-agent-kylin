from __future__ import annotations

import json

import pytest

from adapt_agent.cli import main

CMAKE = """\
cmake_minimum_required(VERSION 3.16)
project(demo LANGUAGES CXX)
find_package(ZLIB REQUIRED)
"""


def _repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "CMakeLists.txt").write_text(CMAKE, encoding="utf-8")
    (repo / "README.md").write_text("build with cmake\n", encoding="utf-8")
    return repo


def test_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0
    assert "初赛 MVP" not in capsys.readouterr().out


def test_unknown_command_exits_two():
    with pytest.raises(SystemExit) as excinfo:
        main(["not-a-command"])
    assert excinfo.value.code == 2


def test_adapt_requires_src():
    with pytest.raises(SystemExit) as excinfo:
        main(["adapt"])
    assert excinfo.value.code == 2


def test_profile_writes_json(tmp_path):
    out = tmp_path / "profile.json"
    assert main(["profile", "--src", str(_repo(tmp_path)), "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["build_system"] == "cmake"


def test_verify_missing_out_returns_two(tmp_path):
    assert main(["verify", "--out", str(tmp_path / "missing")]) == 2


def test_adapt_rejects_zero_jobs(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        main(["adapt", "--src", str(_repo(tmp_path)), "--jobs", "0"])
    assert excinfo.value.code == 2


def test_adapt_rejects_negative_repairs(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        main(["adapt", "--src", str(_repo(tmp_path)), "--max-repairs", "-1"])
    assert excinfo.value.code == 2


def test_cli_version_subcommand(capsys):
    from adapt_agent.cli import main

    assert main(["version"]) == 0
    out = capsys.readouterr().out
    assert "adapt-agent" in out
    assert "构建系统:" in out
