import json
from pathlib import Path

from scripts.selftest import compare, main


def _write_run(root: Path, *, plan_extra=None, decision_ts="t1", profile_name="KeePassXC"):
    root.mkdir(parents=True)
    state = {
        "status": "ok",
        "source_sha256": "src123",
        "phases": {"build": {"status": "ok", "duration_s": 100}},
        "deb": {"size": 1000},
    }
    (root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    plan = {
        "feature_mode": "full",
        "generator": "Ninja",
        "build_type": "Release",
        "cmake_args": ["-DWITH_XC_ALL=ON"],
        "install_packages": ["cmake"],
        "enabled_features": ["WITH_XC_ALL"],
        "disabled_features": [],
    }
    plan.update(plan_extra or {})
    (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (root / "artifacts.json").write_text(
        json.dumps({"items": [{"path": "usr/bin/keepassxc", "kind": "binary"}], "summary": {"counts": {"binaries": 1}}}),
        encoding="utf-8",
    )
    (root / "software-profile.json").write_text(
        json.dumps(
            {
                "identity": {"name": profile_name, "id": "org.keepassxc.KeePassXC", "version": "2.7.4"},
                "desktop": {"file": "x.desktop", "entry": {"Exec": "keepassxc %f", "Icon": "keepassxc", "Categories": "Utility;"}},
                "completeness": {"passed": 15, "total": 15, "items": []},
                "ui": {"files_scanned": 59, "windows": [1, 2], "actions": [1, 2, 3]},
                "runtime": {"libraries": [{"library": "libc.so.6"}, {"library": "libm.so.6"}], "missing": []},
            }
        ),
        encoding="utf-8",
    )
    (root / "verify.json").write_text(
        json.dumps(
            {
                "install_ok": True,
                "version_output": "KeePassXC 2.7.4",
                "ldd_missing": [],
                "desktop_ok": True,
                "deb_readable": True,
                "deb_fields": {"Package": "keepassxc", "Version": "2.7.4", "Architecture": "amd64"},
            }
        ),
        encoding="utf-8",
    )
    decision = {
        "seq": 1,
        "ts": decision_ts,
        "phase": "plan",
        "action": "install_package",
        "target": "cmake",
        "result": "ok",
    }
    (root / "decision-log.jsonl").write_text(json.dumps(decision) + "\n", encoding="utf-8")
    (root / "report.md").write_text(
        "\n".join("## %d. chapter" % i for i in range(1, 9)), encoding="utf-8"
    )


def test_selftest_ignores_timestamps(tmp_path):
    _write_run(tmp_path / "a", decision_ts="t1")
    _write_run(tmp_path / "b", decision_ts="t2")
    result = compare(tmp_path / "a", tmp_path / "b")
    assert result["ok"] is True
    assert result["failures"] == []


def test_selftest_ignores_desktop_file_path(tmp_path):
    _write_run(tmp_path / "a")
    _write_run(tmp_path / "b")
    profile = json.loads((tmp_path / "b" / "software-profile.json").read_text(encoding="utf-8"))
    profile["desktop"]["file"] = "/data/work/adapt/selftest-b/stage/usr/share/applications/x.desktop"
    (tmp_path / "b" / "software-profile.json").write_text(json.dumps(profile), encoding="utf-8")
    result = compare(tmp_path / "a", tmp_path / "b")
    assert result["ok"] is True


def test_selftest_flags_plan_difference(tmp_path):
    _write_run(tmp_path / "a")
    _write_run(tmp_path / "b", plan_extra={"install_packages": ["other"]})
    result = compare(tmp_path / "a", tmp_path / "b")
    assert result["ok"] is False
    assert any(c["check"] == "plan" for c in result["failures"])


def test_selftest_flags_profile_difference(tmp_path):
    _write_run(tmp_path / "a")
    _write_run(tmp_path / "b", profile_name="Other")
    result = compare(tmp_path / "a", tmp_path / "b")
    assert result["ok"] is False
    assert any(c["check"] == "profile" for c in result["failures"])


def test_selftest_size_warning(tmp_path):
    _write_run(tmp_path / "a")
    _write_run(tmp_path / "b")
    state = json.loads((tmp_path / "b" / "state.json").read_text(encoding="utf-8"))
    state["deb"]["size"] = 2000
    (tmp_path / "b" / "state.json").write_text(json.dumps(state), encoding="utf-8")
    result = compare(tmp_path / "a", tmp_path / "b")
    assert any(c["check"] == "deb.size" and c["severity"] == "WARN" for c in result["warnings"])


def test_selftest_cli_writes_reports(tmp_path):
    _write_run(tmp_path / "a")
    _write_run(tmp_path / "b")
    out = tmp_path / "out"
    assert main(["--a", str(tmp_path / "a"), "--b", str(tmp_path / "b"), "--out", str(out)]) == 0
    assert (out / "selftest.json").exists()
    assert (out / "selftest.md").exists()


def test_selftest_missing_run_reports_error(tmp_path):
    _write_run(tmp_path / "a")
    result = compare(tmp_path / "a", tmp_path / "missing")
    assert result["ok"] is False
    assert "缺少 state.json" in result["error"]
    check = result["failures"][0]
    assert check["check"] == "run.exists"
    assert check["a"] is True and check["b"] is False


def test_selftest_missing_run_cli_exit_code(tmp_path):
    _write_run(tmp_path / "a")
    out = tmp_path / "out"
    assert main(["--a", str(tmp_path / "a"), "--b", str(tmp_path / "nope"), "--out", str(out)]) == 1
    text = (out / "selftest.md").read_text(encoding="utf-8")
    assert "无法比较" in text
