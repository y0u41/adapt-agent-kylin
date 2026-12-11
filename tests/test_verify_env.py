
from adapt_agent.env_manifest import build_manifest
from adapt_agent.verify_env import (
    check_headers,
    check_packages,
    check_source,
    check_tools,
    verify,
)

from test_profiler import make_repo


def _make_repo(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    return make_repo(src)


def test_check_packages_reports_missing():
    result = check_packages(["cmake", "ninja-build"], installed={"cmake": "3.16"})
    assert result["ok"] is False
    assert result["missing"] == ["ninja-build"]


def test_check_headers_glob(tmp_path):
    header = tmp_path / "include" / "botan-2" / "botan" / "botan.h"
    header.parent.mkdir(parents=True)
    header.write_text("", encoding="utf-8")
    ok = check_headers([{"package": "libbotan-2-dev", "pattern": str(tmp_path / "include" / "botan-2" / "botan" / "botan.h")}])
    assert ok["ok"] is True
    missing = check_headers([{"package": "x", "pattern": str(tmp_path / "nope" / "*.h")}])
    assert missing["ok"] is False


def test_verify_ok_when_platform_checks_skipped(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    result = verify(manifest, "full", src=src, skip_platform=True)
    assert result["ok"] is True
    assert result["checks"]["packages"]["skipped"] is True


def test_verify_rejects_tampered_manifest(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    manifest["profiles"]["minimal"]["apt"].append("not-in-hash")
    result = verify(manifest, "minimal", src=src, skip_platform=True)
    assert result["ok"] is False
    assert any("manifest_hash" in f for f in result["failures"])


def test_verify_missing_source_fails(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    result = verify(manifest, "minimal", src=tmp_path / "does-not-exist", skip_platform=False)
    assert result["ok"] is False
    assert any("源码目录不存在" in f for f in result["failures"])


def test_check_source_accepts_autotools(tmp_path):
    (tmp_path / "configure").write_text("#!/bin/sh\n", encoding="utf-8")
    assert check_source(tmp_path)["ok"] is True


def test_check_source_rejects_unknown(tmp_path):
    result = check_source(tmp_path)
    assert result["ok"] is False
    assert any("构建系统" in item for item in result["problems"])


def test_check_tools_accepts_any_and_new_enough(monkeypatch):
    import adapt_agent.verify_env as verify_env

    monkeypatch.setattr(verify_env.shutil, "which", lambda name: "/usr/bin/%s" % name)
    monkeypatch.setattr(
        verify_env, "tool_version", lambda name: {"meson": "0.61.2", "gcc": "9.3.0"}.get(name, "")
    )

    result = check_tools({"meson": ">=0.56.0", "gcc": "any"})

    assert result["ok"] is True
    assert result["failed"] == []


def test_check_tools_reports_old_meson_with_hint(monkeypatch):
    import adapt_agent.verify_env as verify_env

    monkeypatch.setattr(verify_env.shutil, "which", lambda name: "/usr/bin/%s" % name)
    monkeypatch.setattr(verify_env, "tool_version", lambda name: "0.53.2")

    result = check_tools({"meson": ">= 0.56.0"})

    assert result["ok"] is False
    assert "0.53.2" in result["failed"][0]
    assert "pip3 install" in result["failed"][0]


def test_check_tools_reports_missing_binary(monkeypatch):
    import adapt_agent.verify_env as verify_env

    monkeypatch.setattr(verify_env.shutil, "which", lambda name: None)

    result = check_tools({"meson": "any"})

    assert result["ok"] is False
    assert "未安装" in result["failed"][0]
