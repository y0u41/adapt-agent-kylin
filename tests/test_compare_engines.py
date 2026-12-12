import json

from scripts import compare_engines as ce


def _run(tmp_path, name, state, report="# x\n## 1. a\n## 2. b\n15 / 15 4.78 373\n"):
    root = tmp_path / name
    root.mkdir()
    (root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    (root / "report.md").write_text(report, encoding="utf-8")
    return root


def test_compare_ignores_timestamps(tmp_path):
    left = _run(
        tmp_path,
        "legacy",
        {"status": "ok", "out": "/a", "started_at": "t1", "duration_s": 1},
    )
    right = _run(
        tmp_path,
        "next",
        {"status": "ok", "out": "/b", "started_at": "t2", "duration_s": 2},
    )
    assert ce.compare_json(left, right) == []


def test_compare_ignores_deb_noise(tmp_path):
    left = _run(tmp_path, "legacy", {"deb": {"sha256": "a", "size": 1, "path": "/a"}})
    right = _run(tmp_path, "next", {"deb": {"sha256": "b", "size": 2, "path": "/b"}})
    assert ce.compare_json(left, right) == []


def test_normalize_root_replaces_output_dir(tmp_path):
    left = tmp_path / "legacy"
    left.mkdir()
    assert ce.normalize_root(str(left / "stage"), left) == "<OUT>/stage"
    data = {"log": "x %s/y" % left}
    assert ce.normalize_root(data, left)["log"] == "x <OUT>/y"


def test_compare_ignores_out_paths_in_values(tmp_path):
    left = _run(tmp_path, "legacy", {"deb": {"path": str(tmp_path / "legacy" / "x.deb")}})
    right = _run(tmp_path, "next", {"deb": {"path": str(tmp_path / "next" / "x.deb")}})
    assert ce.compare_json(left, right) == []


def test_compare_detects_value(tmp_path):
    left = _run(tmp_path, "legacy", {"status": "ok"})
    right = _run(tmp_path, "next", {"status": "fail"})
    diffs = ce.compare_json(left, right)
    assert any("status" in item for item in diffs)


def test_compare_report_token(tmp_path):
    left = _run(tmp_path, "legacy", {})
    right = _run(tmp_path, "next", {}, report="# x\n## 1. a\n")
    assert ce.compare_report(left, right)


def test_check_complete_rejects_failed_run(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    (root / "state.json").write_text(
        json.dumps({"status": "fail", "failed_phase": "preflight"}), encoding="utf-8"
    )
    for name in ("plan.json", "verify.json", "software-profile.json", "report.md"):
        (root / name).write_text("{}", encoding="utf-8")
    problems = ce.check_complete(root, "full")
    assert any("不是成功运行" in item for item in problems)


def test_check_complete_accepts_full_run(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    (root / "state.json").write_text(json.dumps({"status": "ok"}), encoding="utf-8")
    for name in ("plan.json", "verify.json", "software-profile.json", "report.md"):
        (root / name).write_text("{}", encoding="utf-8")
    assert ce.check_complete(root, "full") == []


def test_compare_report_ignores_timing_numbers(tmp_path):
    left = _run(tmp_path, "legacy", {})
    right = _run(
        tmp_path,
        "next",
        {},
        report="# x\n## 1. a\n## 2. b\n核心 10/10，GUI 5/5\n",
    )
    # 仅为数字/文案差异，不应被当成行为差异
    assert ce.compare_report(left, right) == []


def test_compare_report_detects_identity_mismatch(tmp_path):
    left = _run(tmp_path, "legacy", {}, report="# x\n## 1. a\n| 软件 | KeePassXC |\n")
    right = _run(tmp_path, "next", {}, report="# x\n## 1. a\n| 软件 | other |\n")
    diffs = ce.compare_report(left, right)
    assert any("软件" in item for item in diffs)


def test_normalize_root_handles_linux_paths_on_windows(tmp_path):
    from pathlib import Path

    data = {"install": {"root": "/data/work/adapt/kpxc/stage"}}
    out = ce.normalize_root(data, Path("/data/work/adapt/kpxc"))
    assert out["install"]["root"] == "<OUT>/stage"


def test_compare_json_uses_declared_roots(tmp_path):
    from pathlib import Path

    left = tmp_path / "legacy"
    right = tmp_path / "next"
    left.mkdir()
    right.mkdir()
    payload = {"install": {"root": "/data/work/adapt/kpxc/stage"}}
    (left / "software-profile.json").write_text(json.dumps(payload), encoding="utf-8")
    (right / "software-profile.json").write_text(json.dumps(payload), encoding="utf-8")

    problems = ce.compare_json(
        left,
        right,
        legacy_root=Path("/data/work/adapt/kpxc"),
        next_root=Path("/data/work/adapt/kpxc"),
    )

    assert problems == []
