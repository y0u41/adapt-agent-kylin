import json

from adapt_agent.escalate import build_escalate, classify_reason, write_escalate


def test_classify_reason_prefers_source_signals():
    assert (
        classify_reason(
            "configure", "meson.build:1:0: ERROR: Meson version is 0.53.2 but project requires >= 0.56.0", []
        )
        == "tool_version"
    )
    assert classify_reason("configure", "源码目录缺少受支持的构建系统", []) == "unsupported_build_system"
    assert classify_reason("build", "fatal error: zlib.h: No such file", []) == "missing_dependency"
    assert classify_reason("configure", "KYSEC: 权限不够", []) == "security_policy"
    assert classify_reason("build", "collect2: ld returned 1", []) == "build_failed"


def test_build_escalate_collects_evidence(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "configure.log").write_text(
        "line 1\nmeson.build:1:0: ERROR: Meson version is 0.53.2 but project requires >= 0.56.0\n",
        encoding="utf-8",
    )
    (tmp_path / "state.json").write_text(
        json.dumps({"src": "/data/work/baseline/demo", "failed_phase": "configure", "options": {"jobs": 2}}),
        encoding="utf-8",
    )
    (tmp_path / "plan.json").write_text(json.dumps({"build_system": "meson"}), encoding="utf-8")

    escalate = build_escalate(
        tmp_path, "configure", "RuntimeError: configure 失败", log_names=["logs/configure.log"]
    )

    assert escalate["phase"] == "configure"
    assert escalate["reason_class"] == "tool_version"
    assert escalate["context"]["build_system"] == "meson"
    assert escalate["evidence"]["logs"][0]["path"] == "logs/configure.log"
    assert "Meson version" in escalate["evidence"]["logs"][0]["tail"]
    assert any("工具" in step or "版本" in step for step in escalate["next_steps"])
    assert "run.sh" in escalate["reproduce"]


def test_build_escalate_marks_missing_logs(tmp_path):
    escalate = build_escalate(tmp_path, "package", "打包失败", log_names=["logs/package.log"])

    assert escalate["evidence"]["logs"] == []
    assert escalate["reason_class"] == "package_failed"
    assert escalate["next_steps"]


def test_every_pipeline_phase_has_next_steps(tmp_path):
    from adapt_agent.pipeline import PHASES

    for phase in PHASES:
        escalate = build_escalate(tmp_path, phase, "%s 阶段失败" % phase)

        assert escalate["next_steps"], "%s 缺少下一步建议" % phase
        assert escalate["reason_class"]


def test_write_escalate_creates_file(tmp_path):
    path = write_escalate(tmp_path, "build", "编译失败")

    assert path == tmp_path / "escalate.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["kind"] == "escalate"


def test_pipeline_failure_hook_records_escalate(tmp_path, monkeypatch):
    from adapt_agent import pipeline

    events = {}

    class FakePipeline:
        def __init__(self):
            self.state = {}
            self.out = tmp_path

        def write_escalate(self, name, exc):
            events["phase"] = name
            return tmp_path / "escalate.json"

        def save_state(self):
            events["saved"] = True

    monkeypatch.setattr(
        pipeline, "report_step", lambda pipe: events.__setitem__("reported", True)
    )
    fake = FakePipeline()
    pipeline.AdaptPipeline.on_failure(fake, "configure", RuntimeError("boom"))

    assert fake.state["escalate"] == "escalate.json"
    assert fake.state["failed_phase"] == "configure"
    assert fake.state["status"] == "fail"
    assert events == {"phase": "configure", "saved": True, "reported": True}
