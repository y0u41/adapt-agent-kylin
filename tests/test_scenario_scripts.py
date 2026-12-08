import json

from scripts.make_scenario_env import main as make_env
from scripts.summarize_run import summarize


def test_make_scenario_env_drops_package(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(
        json.dumps({"apt": {"qtbase5-dev": "5.12.12", "zlib1g-dev": "1.2"}}),
        encoding="utf-8",
    )
    out = tmp_path / "scenario.json"
    assert make_env(["--base", str(base), "--drop", "qtbase5-dev", "--out", str(out), "--name", "a"]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "qtbase5-dev" not in data["apt"]
    assert "zlib1g-dev" in data["apt"]
    assert data["scenario"]["name"] == "a"


def test_summarize_run(tmp_path):
    out = tmp_path / "run"
    out.mkdir()
    (out / "state.json").write_text(
        json.dumps(
            {
                "status": "ok",
                "phases": {"build": {"status": "ok"}},
                "llm": {"adopted": 2},
                "diagnosis": [{"status": "ok"}],
            }
        ),
        encoding="utf-8",
    )
    (out / "verify.json").write_text(
        json.dumps({"install_ok": True, "version_output": "2.7.4", "ldd_missing": []}),
        encoding="utf-8",
    )
    (out / "software-profile.json").write_text(
        json.dumps({"completeness": {"passed": 15, "total": 15}}), encoding="utf-8"
    )
    (out / "decision-log.jsonl").write_text(
        json.dumps({"result": "ok"}) + "\n" + json.dumps({"result": "pending"}) + "\n",
        encoding="utf-8",
    )
    (out / "audit").mkdir()
    (out / "audit" / "llm-calls.jsonl").write_text(
        json.dumps({"status": "ok"}) + "\n", encoding="utf-8"
    )
    data = summarize(out)
    assert data["status"] == "ok"
    assert data["llm_calls"] == 1
    assert data["diagnoses"] == 1
    assert data["pending"] == 1
    assert data["profile"] == "15/15"
