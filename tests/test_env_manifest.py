import json

from adapt_agent.env_manifest import (
    build_manifest,
    dump_manifest,
    load_manifest,
    manifest_hash,
    profile_packages,
    validate_manifest,
)

from test_profiler import make_repo


def _add_hidden_deps(src):
    src.joinpath("src", "ykcore").mkdir(parents=True)
    src.joinpath("src", "ykcore", "ykcore.c").write_text(
        '#include <libusb.h>\n#include <qpa/qplatformnativeinterface.h>\n',
        encoding="utf-8",
    )


def _make_repo(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    return make_repo(src)


def test_manifest_contains_core_and_hidden_packages(tmp_path):
    src = _make_repo(tmp_path)
    _add_hidden_deps(src)
    manifest = build_manifest(src)

    assert manifest["manifest_hash"] == manifest_hash(manifest)
    assert not validate_manifest(manifest)

    minimal = profile_packages(manifest, "minimal")
    full = profile_packages(manifest, "full")
    assert "cmake" in minimal
    assert "qtbase5-dev" in minimal
    assert set(minimal) <= set(full)
    assert "qtbase5-private-dev" in full
    assert "libusb-1.0-0-dev" in full

    hidden = {i["package"] for i in manifest["audit"]["hidden_packages"]}
    assert "qtbase5-private-dev" in hidden
    assert "libusb-1.0-0-dev" in hidden
    assert manifest["audit"]["includes"]


def test_thirdparty_without_ykcore_does_not_break_manifest(tmp_path):
    """KeePassXC 的真实布局：有 src/thirdparty，但没有 src/ykcore。

    旧实现把 `hidden_packages.setdefault(libusb...)` 写在了 if 之外，
    这种布局会让 bootstrap 直接抛 UnboundLocalError。
    """
    src = _make_repo(tmp_path)
    third = src / "src" / "thirdparty"
    third.mkdir(parents=True)
    (third / "helper.c").write_text("int helper(void);\n", encoding="utf-8")

    manifest = build_manifest(src)

    assert manifest["audit"]["thirdparty"]
    assert not validate_manifest(manifest)


def test_manifest_roundtrip_and_tamper_detection(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    path = dump_manifest(manifest, tmp_path / "env-manifest.json")
    loaded = load_manifest(path)
    assert loaded == manifest

    loaded["profiles"]["full"]["apt"].append("evil-package")
    problems = validate_manifest(loaded)
    assert any("manifest_hash" in p for p in problems)


def test_manifest_rejects_tool_version_mismatch(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    manifest["tool_version"] = "0.0.0-other"
    manifest["manifest_hash"] = manifest_hash(manifest)
    problems = validate_manifest(manifest)
    assert any("tool_version" in p for p in problems)


def test_manifest_header_checks_cover_private_qt(tmp_path):
    """KeePassXC 的项目专属检查项来自知识库，不再强加给所有项目。"""
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    patterns = [h["pattern"] for h in manifest["profiles"]["full"]["headers"]]
    assert not any("qplatformnativeinterface.h" in p for p in patterns)

    from adapt_agent import kb

    checks = kb.headers_by_package()
    assert any("qplatformnativeinterface.h" in p for p in checks["qtbase5-private-dev"])
    assert any("libusb-1.0/libusb.h" in p for p in checks["libusb-1.0-0-dev"])


def test_manifest_is_json_serializable(tmp_path):
    src = _make_repo(tmp_path)
    manifest = build_manifest(src)
    text = json.dumps(manifest, ensure_ascii=False)
    assert "manifest_hash" in text


def test_meson_tool_packages_in_both_profiles(tmp_path):
    from adapt_agent.env_manifest import build_manifest

    src = tmp_path / "mesonproj"
    src.mkdir()
    (src / "meson.build").write_text(
        "project('demo', 'c')\ndependency('zlib')\n", encoding="utf-8"
    )

    manifest = build_manifest(src)

    for profile in ("minimal", "full"):
        apt = manifest["profiles"][profile]["apt"]
        assert "meson" in apt
        assert "ninja-build" in apt


def test_meson_manifest_reads_declared_version_and_drops_cmake(tmp_path):
    from adapt_agent.env_manifest import build_manifest

    src = tmp_path / "mesonproj"
    src.mkdir()
    (src / "meson.build").write_text(
        "project('demo', 'c', meson_version: '>= 0.56.0')\n", encoding="utf-8"
    )

    manifest = build_manifest(src)

    assert manifest["checks"]["tools"]["meson"] == ">= 0.56.0"
    assert "cmake" not in manifest["checks"]["tools"]
    assert "cmake" not in manifest["checks"]["commands"]
    assert "meson" in manifest["checks"]["commands"]


def test_cmake_manifest_keeps_cmake_requirement(tmp_path):
    from adapt_agent.env_manifest import build_manifest

    src = tmp_path / "cmakeproj"
    src.mkdir()
    (src / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(demo)\n", encoding="utf-8"
    )

    manifest = build_manifest(src)

    assert manifest["checks"]["tools"]["cmake"] == ">=3.16"
    assert "cmake" in manifest["checks"]["commands"]
    assert "meson" not in manifest["checks"]["tools"]
