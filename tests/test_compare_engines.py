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


def test_compare_detects_value(tmp_path):
    left = _run(tmp_path, "legacy", {"status": "ok"})
    right = _run(tmp_path, "next", {"status": "fail"})
    diffs = ce.compare_json(left, right)
    assert any("status" in item for item in diffs)


def test_compare_report_token(tmp_path):
    left = _run(tmp_path, "legacy", {})
    right = _run(tmp_path, "next", {}, report="# x\n## 1. a\n")
    assert ce.compare_report(left, right)
