import json

from scripts.check_llm_audit import check_rows, main


def _row(**overrides):
    row = {
        "call_id": "llm-0001",
        "status": "ok",
        "model": "DeepSeek V4.1 Flash 1017",
        "request_preview": '{"error":"Could NOT find Qt5"}',
    }
    row.update(overrides)
    return row


def test_audit_accepts_clean_rows():
    assert check_rows([_row()]) == []


def test_audit_rejects_absolute_path():
    problems = check_rows([_row(request_preview='{"file":"/data/work/src/x.cpp"}')])
    assert any("absolute_posix" in p for p in problems)


def test_audit_rejects_source_include():
    problems = check_rows([_row(request_preview='#include <QtCore/QtCore>')])
    assert any("source_include" in p for p in problems)


def test_audit_rejects_key(tmp_path):
    path = tmp_path / "audit.jsonl"
    path.write_text(json.dumps(_row(request_preview="api_key=secret")) + "\n", encoding="utf-8")
    rc = main([str(path)])
    assert rc == 1


def test_audit_cli_accepts_clean_file(tmp_path, capsys):
    path = tmp_path / "audit.jsonl"
    path.write_text(json.dumps(_row()) + "\n", encoding="utf-8")
    assert main([str(path)]) == 0
