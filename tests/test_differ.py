from adapt_agent.differ import diff, load_kb, version_lt
from adapt_agent.profiler import profile_repo

from test_profiler import make_repo

QT_APT = {
    "qtbase5-dev": "5.15.2+dfsg-9",
    "qtbase5-dev-tools": "5.15.2+dfsg-9",
    "qttools5-dev": "5.15.2-5",
    "qttools5-dev-tools": "5.15.2-5",
}


def _env(**overrides):
    env = {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "apt": dict(QT_APT),
        "pkg_config": {"Qt5Core": "5.15.2"},
        "toolchain": {},
    }
    env["apt"].update(overrides.pop("apt", {}))
    env["pkg_config"].update(overrides.pop("pkg_config", {}))
    env.update(overrides)
    return env


def test_missing_and_optional(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env(apt={"libgcrypt20-dev": "1.8.5"}))

    by_name = {i.name: i for i in result.items}
    assert by_name["Qt5"].status == "ok"
    assert by_name["ZLIB"].status == "missing"
    assert by_name["QuaZip"].status == "optional"
    assert result.summary["blocking"] >= 1
    assert "zlib1g-dev" in result.summary["install_plan"]


def test_version_low_detected(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env(pkg_config={"Qt5Core": "5.12.8"}))
    qt = next(i for i in result.items if i.name == "Qt5")
    assert qt.status == "version_low"
    assert qt.installed.get("Qt5Core") == "5.12.8"


def test_unknown_mapping_is_explicit(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env(apt={"libgcrypt20-dev": "1.8.5", "zlib1g-dev": "1.2.11"}))
    # Asciidoctor 在知识库中有映射，这里临时移除以验证 unknown 分支
    kb = load_kb()
    kb["mappings"] = [m for m in kb["mappings"] if m["find_package"] != "Asciidoctor"]
    result = diff(profile, _env(), kb)
    statuses = {i.name: i.status for i in result.items}
    assert statuses["Asciidoctor"] == "unknown"


def test_debian_depends_reported_missing(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    names = {i.name for i in result.items if i.source == "debian"}
    assert {"debhelper-compat", "libargon2-dev", "libgcrypt20-dev"} <= names


def test_version_compare():
    assert version_lt("5.12.8", "5.15")
    assert not version_lt("5.15.2", "5.15")
    assert version_lt("1.2", "1.10")


def test_non_numeric_version_is_not_low(tmp_path):
    """pkg-config 输出混进描述词时（v0.1 的 bug：Qt5X11Extras -> "Qt5"），不能判 version_low。"""
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env(pkg_config={"Qt5Core": "Qt5"}))
    qt = next(i for i in result.items if i.name == "Qt5")
    assert qt.status == "ok"
    assert "未参与比较" in qt.note
    assert result.summary["version_low"] == 0


def test_probe_pkg_config_reads_modversion(monkeypatch):
    """--list-all 只有名字+描述，版本要走 --modversion。"""
    from adapt_agent import prober

    calls = []

    def fake_run(cmd, timeout=60):
        calls.append(cmd)
        if cmd[1] == "--list-all":
            return 0, "Qt5Core  Qt5 Core - Qt5 Core library\nzlib  zlib - compression\n", ""
        if cmd[1] == "--modversion":
            assert cmd[2:] == ["Qt5Core", "zlib"]
            return 0, "5.12.12\n1.2.11\n", ""
        return 127, "", "unexpected"

    monkeypatch.setattr(prober.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(prober, "run", fake_run)
    modules, warn = prober._probe_pkg_config()
    assert warn is None
    assert modules == {"Qt5Core": "5.12.12", "zlib": "1.2.11"}
    assert calls[0][1] == "--list-all"
