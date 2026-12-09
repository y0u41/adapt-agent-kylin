from __future__ import annotations

import json

from scripts.eval_metrics import analyze, render_markdown, summarize


def _write_run(root, decisions, state=None, calls=None):
    root.mkdir(parents=True)
    lines = [json.dumps(item, ensure_ascii=False) for item in decisions]
    (root / "decision-log.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "state.json").write_text(json.dumps(state or {}, ensure_ascii=False), encoding="utf-8")
    if calls is not None:
        (root / "audit").mkdir()
        (root / "audit" / "llm-calls.jsonl").write_text(
            "\n".join(json.dumps(item) for item in calls) + "\n", encoding="utf-8"
        )


def test_empty_run(tmp_path):
    row = analyze(tmp_path / "empty")
    assert row["decisions"] == 0
    summary = summarize([row])
    assert summary["backfill_rate"] == 0.0
    assert summary["first_pass_rate"] == 0.0


def test_counts_backfill_and_evidence(tmp_path):
    run = tmp_path / "run"
    _write_run(
        run,
        [
            {"action": "install_package", "evidence": "log:1", "rationale": "r", "expected": "e", "result": "ok"},
            {"action": "set_cmake_option", "evidence": "log:2", "rationale": "r", "expected": "e", "result": "pending"},
            {"action": "disable_optional_feature", "evidence": "", "rationale": "r", "expected": "e", "result": "ok"},
        ],
        state={"phases": {"build": {"status": "ok", "attempts": 2}}},
        calls=[{"status": "ok"}, {"status": "error", "fallback": True}],
    )
    row = analyze(run)
    assert row["decisions"] == 3
    assert row["backfilled"] == 2
    assert row["complete"] == 2
    assert row["repairs"] == 3
    assert row["first_pass"] is False
    assert row["llm_calls"] == 2
    assert row["llm_fallbacks"] == 1

    summary = summarize([row])
    assert summary["backfill_rate"] == round(2 / 3, 4)
    assert summary["evidence_rate"] == round(2 / 3, 4)


def test_escalation_and_rejections(tmp_path):
    run = tmp_path / "run"
    _write_run(
        run,
        [{"action": "escalate", "evidence": "x", "rationale": "r", "expected": "e", "result": "escalated"}],
        state={
            "phases": {"build": {"status": "ok", "attempts": 1}},
            "llm": {"validation_errors": ["bad action"]},
            "diagnosis": [{"problems": ["unknowable"]}],
        },
        calls=[{"status": "ok"}],
    )
    row = analyze(run)
    assert row["escalations"] == 1
    assert row["rejected"] == 2
    assert row["first_pass"] is True
    summary = summarize([row])
    assert summary["rejection_rate"] == 2.0


def test_markdown_contains_summary(tmp_path):
    run = tmp_path / "run"
    _write_run(
        run,
        [{"action": "install_package", "evidence": "e", "rationale": "r", "expected": "x", "result": "ok"}],
        state={"phases": {"build": {"status": "ok", "attempts": 1}}},
        calls=[],
    )
    rows = [analyze(run)]
    text = render_markdown(rows, summarize(rows))
    assert "决策质量指标" in text
    assert "100.0%" in text
    assert "| 运行 |" in text
    assert "run（" in text
