from __future__ import annotations

import json

from scripts.summarize_analysis import summarize


def test_summarize_reports_counts(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "deps-diff.json").write_text(
        json.dumps({"summary": {"blocking": 2, "unknown": 1, "optional": 3}}), encoding="utf-8"
    )
    (out / "decision-log.jsonl").write_text('{"a":1}\n\n{"a":2}\n', encoding="utf-8")
    lines = summarize(out)
    assert lines[0] == "阻塞=2 未知=1 可选=3"
    assert lines[1] == "决策五元组=2 条（result=pending）"
    assert any("report.md" in line for line in lines)


def test_summarize_without_log(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "deps-diff.json").write_text(
        json.dumps({"summary": {"blocking": 0, "unknown": 0, "optional": 0}}), encoding="utf-8"
    )
    lines = summarize(out)
    assert lines[1] == "决策五元组=0 条（result=pending）"
