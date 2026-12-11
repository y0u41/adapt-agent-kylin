
from adapt_agent.packager import (
    DebMeta,
    control_text,
    detect_package_name,
    detect_version,
    find_main_binary,
    installed_size_kb,
)


def test_detect_name_and_version(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text(
        'project(KeePassXC VERSION 2.7.4 LANGUAGES CXX)\n', encoding="utf-8"
    )
    assert detect_package_name(tmp_path) == "keepassxc"
    assert detect_version(tmp_path) == "2.7.4"


def test_detect_version_keepassxc_style(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text(
        'project(KeePassXC)\n'
        'set(KEEPASSXC_VERSION_MAJOR "2")\n'
        'set(KEEPASSXC_VERSION_MINOR "7")\n'
        'set(KEEPASSXC_VERSION_PATCH "4")\n',
        encoding="utf-8",
    )
    assert detect_version(tmp_path) == "2.7.4"


def test_control_text_contains_required_fields():
    meta = DebMeta(
        package="keepassxc",
        version="2.7.4-1kylin1",
        architecture="amd64",
        depends=["libc6 (>= 2.29)", "libqt5core5a"],
        summary="KeePassXC test package",
    )
    text = control_text(meta, 1234)
    assert "Package: keepassxc" in text
    assert "Version: 2.7.4-1kylin1" in text
    assert "Depends: libc6 (>= 2.29), libqt5core5a" in text
    assert "Installed-Size: 1234" in text
    assert text.endswith("\n")


def test_installed_size_and_main_binary(tmp_path):
    (tmp_path / "usr" / "bin").mkdir(parents=True)
    binary = tmp_path / "usr" / "bin" / "keepassxc"
    binary.write_bytes(b"\x7fELF" + b"0" * 1024)
    assert installed_size_kb(tmp_path) >= 1
    assert find_main_binary(tmp_path, "keepassxc") == "usr/bin/keepassxc"


def test_detect_autotools_identity(tmp_path):
    (tmp_path / "configure.ac").write_text(
        "AC_INIT([jq], [1.7.1], [jq@example.com])\n", encoding="utf-8"
    )
    assert detect_package_name(tmp_path) == "jq"
    assert detect_version(tmp_path) == "1.7.1"


def test_detect_meson_identity(tmp_path):
    (tmp_path / "meson.build").write_text(
        "project('fastfetch', 'c', version: '2.18.1', license: 'MIT')\n",
        encoding="utf-8",
    )
    assert detect_package_name(tmp_path) == "fastfetch"
    assert detect_version(tmp_path) == "2.18.1"


def test_detect_generic_version_file(tmp_path):
    (tmp_path / "VERSION").write_text("3.4.5\n", encoding="utf-8")
    assert detect_version(tmp_path) == "3.4.5"


def test_detect_autotools_identity_from_configure(tmp_path):
    (tmp_path / "configure").write_text(
        "PACKAGE_NAME='jq'\nPACKAGE_VERSION='1.7.1'\n", encoding="utf-8"
    )
    assert detect_package_name(tmp_path) == "jq"
    assert detect_version(tmp_path) == "1.7.1"


def test_detect_identity_from_versioned_dir_name(tmp_path):
    from adapt_agent.packager import detect_package_name, detect_version

    src = tmp_path / "lz4-1.9.4"
    src.mkdir()
    (src / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")

    assert detect_package_name(src) == "lz4"
    assert detect_version(src) == "1.9.4"


def test_detect_identity_keeps_unversioned_dir(tmp_path):
    from adapt_agent.packager import detect_package_name, detect_version

    src = tmp_path / "busybox"
    src.mkdir()
    (src / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")

    assert detect_package_name(src) == "busybox"
    assert detect_version(src) == "0.0.0"


def test_control_text_declares_replaces():
    from adapt_agent.packager import DebMeta, control_text

    meta = DebMeta(
        package="zlib",
        version="1.3.1-1kylin1",
        replaces=["zlib1g-dev"],
    )

    text = control_text(meta, 300)

    assert "Replaces: zlib1g-dev" in text


def test_file_conflicts_strips_arch_and_ignores_self(tmp_path, monkeypatch):
    import adapt_agent.packager as packager

    stage = tmp_path / "stage"
    (stage / "usr/include").mkdir(parents=True)
    (stage / "usr/include/zconf.h").write_text("", encoding="utf-8")
    (stage / "usr/include/new.h").write_text("", encoding="utf-8")

    answers = {
        "/usr/include/zconf.h": "zlib1g-dev:amd64: /usr/include/zconf.h\nzlib: /usr/include/zconf.h\n",
        "/usr/include/new.h": "",
    }
    monkeypatch.setattr(
        packager,
        "_run_capture",
        lambda cmd, cwd=None: (0, answers.get(cmd[-1], ""), ""),
    )

    assert packager.file_conflicts(stage, "zlib") == ["zlib1g-dev"]
