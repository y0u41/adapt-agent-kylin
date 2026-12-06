import pytest

from adapt_agent.artifacts import collect_artifacts


def _touch(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def test_collect_artifacts_from_stage(tmp_path):
    stage = tmp_path / "stage"
    _touch(stage / "usr/bin/keepassxc", b"\x7fELF" + b"0" * 64)
    _touch(stage / "usr/share/applications/org.keepassxc.KeePassXC.desktop", b"[Desktop Entry]\nName=KeePassXC\n")
    _touch(stage / "usr/share/icons/hicolor/256x256/apps/keepassxc.png", b"png")
    _touch(stage / "usr/share/metainfo/org.keepassxc.KeePassXC.appdata.xml", b"<component/>")
    _touch(stage / "usr/share/mime/packages/keepassxc.xml", b"<mime-info/>")

    report = collect_artifacts(stage)
    counts = report.summary["counts"]
    assert counts.get("binaries") == 1
    assert counts.get("desktop") == 1
    assert counts.get("icons") == 1
    assert counts.get("appdata") == 1
    assert report.summary["has_binary"]
    assert report.summary["has_desktop"]
    assert report.summary["has_icon"]
    assert report.summary["has_appdata"]


def test_collect_artifacts_marks_symlinks(tmp_path):
    stage = tmp_path / "stage"
    target = stage / "usr/lib/libfoo.so.1"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"\x7fELF")
    try:
        (stage / "usr/lib/libfoo.so").symlink_to(target.name)
    except OSError:
        pytest.skip("当前平台不允许创建符号链接")

    report = collect_artifacts(stage)
    libs = [i for i in report.items if i.kind == "libraries"]
    assert any(i.target for i in libs)
