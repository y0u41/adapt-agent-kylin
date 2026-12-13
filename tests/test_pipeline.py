import json
import sys
from types import SimpleNamespace

import adapt_agent.pipeline as pipeline
from adapt_agent.pipeline import AdaptOptions, run_adapt

from test_profiler import make_repo


def test_dry_run_pipeline(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    env = {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "kernel": "5.4.18",
        "apt": {
            "qtbase5-dev": "5.12.12",
            "qtbase5-dev-tools": "5.12.12",
            "qttools5-dev": "5.12.12",
            "qttools5-dev-tools": "5.12.12",
            "zlib1g-dev": "1.2.11",
            "libgcrypt20-dev": "1.8.5",
            "libargon2-dev": "0~20171227",
        },
        "pkg_config": {"Qt5Core": "5.12.12"},
        "toolchain": {},
        "resources": {},
        "warnings": [],
    }
    env_path = tmp_path / "env.json"
    env_path.write_text(json.dumps(env), encoding="utf-8")

    # 在 Windows 上模拟 Linux 工具链存在
    from adapt_agent.detector import preflight as detector_preflight

    monkeypatch.setattr(detector_preflight, "which", lambda name: "/usr/bin/%s" % name)

    out = tmp_path / "out"
    rc = run_adapt(
        AdaptOptions(
            src=str(src),
            out=str(out),
            dry_run=True,
            install_deps=False,
            env_replay=str(env_path),
            feature_mode="minimal",
        )
    )
    assert rc == 0
    for name in ("repo-profile.json", "deps-diff.json", "plan.json", "report.md", "state.json"):
        assert (out / name).exists(), name
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["phases"]["preflight"]["status"] == "ok"
    assert state["phases"]["analyze"]["status"] == "ok"
    assert state["phases"]["plan"]["status"] == "ok"
    assert state["phases"]["report"]["status"] == "ok"
    assert state["status"] == "ok"


def test_adapt_refuses_without_bootstrap_manifest(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)

    out = tmp_path / "out"
    rc = run_adapt(
        AdaptOptions(
            src=str(src),
            out=str(out),
            install_deps=False,
            feature_mode="minimal",
        )
    )
    assert rc == 1
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    errors = " ".join(e["error"] for e in state.get("errors", []))
    assert "env-manifest" in errors
    assert not (out / "plan.json").exists()


def test_input_hash_changes_with_feature_mode(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    pipe = pipeline.AdaptPipeline(AdaptOptions(src=str(src), out=str(tmp_path / "out"), feature_mode="full"))
    first = pipe._input_hash("abc")
    pipe.opt.feature_mode = "minimal"
    second = pipe._input_hash("abc")
    assert first != second
    assert first["tool_version"]


def test_can_resume_requires_input_hash_and_artifacts(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    out = tmp_path / "out"
    (out / "build").mkdir(parents=True)
    (out / "build" / "build.ninja").write_text("", encoding="utf-8")
    pipe = pipeline.AdaptPipeline(AdaptOptions(src=str(src), out=str(out)))
    pipe.state = {
        "input_hash": {"source_sha256": "abc"},
        "phases": {"configure": {"status": "ok"}},
    }
    assert pipe.can_resume("configure") is True
    pipe.opt.fresh = True
    assert pipe.can_resume("configure") is False
    pipe.opt.fresh = False
    pipe.state.pop("input_hash")
    assert pipe.can_resume("configure") is False


def test_manifest_gate_reads_bootstrap_and_blocks_not_ready(tmp_path, monkeypatch):
    import pytest

    from adapt_agent.detector import preflight
    from adapt_agent.env_manifest import build_manifest, dump_manifest

    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    boot = tmp_path / "bootstrap"
    boot.mkdir()
    dump_manifest(build_manifest(src), boot / "env-manifest.json")

    monkeypatch.setattr(
        "adapt_agent.verify_env.verify",
        lambda *args, **kwargs: {"ok": True, "failures": []},
    )
    opts = AdaptOptions(src=str(src), out=str(tmp_path / "min"))

    (boot / "bootstrap.json").write_text(json.dumps({"ready": True}), encoding="utf-8")
    preflight.check_manifest_gate(pipeline.AdaptPipeline(opts))

    (boot / "bootstrap.json").write_text(json.dumps({"ready": False}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="bootstrap 未通过"):
        preflight.check_manifest_gate(pipeline.AdaptPipeline(opts))


def test_run_capture_returns_partial_output_on_timeout():
    from adapt_agent.runner import run_capture

    code, out, _ = run_capture(
        [sys.executable, "-c", "import time; print('hello', flush=True); time.sleep(5)"],
        timeout=1,
    )
    assert code == 124
    assert "hello" in out


class _FakeLLMClient:
    def __init__(self, data):
        from types import SimpleNamespace

        self.config = SimpleNamespace(provider="fake", model="fake-model")
        self.data = data

    def complete_json(self, *args, **kwargs):
        from adapt_agent.llm import LLMResult

        return LLMResult(ok=True, data=self.data, call_id="llm-0001", status="ok")


def _env_replay(tmp_path):
    env = {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "kernel": "5.4.18",
        "apt": {
            "qtbase5-dev": "5.12.12",
            "qtbase5-dev-tools": "5.12.12",
            "qttools5-dev": "5.12.12",
            "qttools5-dev-tools": "5.12.12",
            "zlib1g-dev": "1.2.11",
            "libgcrypt20-dev": "1.8.5",
            "libargon2-dev": "0~20171227",
        },
        "pkg_config": {"Qt5Core": "5.12.12"},
        "toolchain": {},
        "resources": {},
        "warnings": [],
    }
    path = tmp_path / "env.json"
    path.write_text(json.dumps(env), encoding="utf-8")
    return str(path)


def test_planner_applies_valid_llm_review(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    out = tmp_path / "out"
    review = {
        "source": "llm",
        "confidence": 0.84,
        "llm_review": {
            "changes": [
                {
                    "action": "disable_optional_feature",
                    "target": "WITH_XC_BROWSER",
                    "reason": "环境不满足浏览器集成",
                },
                {
                    "action": "install_package",
                    "target": "libquazip5-dev",
                    "reason": "KeeShare 需要",
                },
            ]
        },
    }
    pipe = pipeline.AdaptPipeline(
        AdaptOptions(
            src=str(src),
            out=str(out),
            feature_mode="auto",
            env_replay=_env_replay(tmp_path),
            llm_client=_FakeLLMClient(review),
        )
    )
    pipe.analyze()
    pipe.plan_build()

    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    assert plan["source"] == "llm"
    assert "-DWITH_XC_BROWSER=OFF" in plan["cmake_args"]
    assert "libquazip5-dev" in plan["install_packages"]
    assert plan["llm_review"]["changes"]

    decisions = [
        json.loads(line)
        for line in (out / "decision-log.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(d["phase"] == "plan" and d["action"] == "install_package" for d in decisions)


def test_planner_rejects_invalid_llm_review(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    out = tmp_path / "out"
    review = {
        "source": "llm",
        "confidence": 0.9,
        "llm_review": {
            "changes": [
                {
                    "action": "install_package",
                    "target": "definitely-not-a-package",
                    "reason": "x",
                }
            ]
        },
    }
    pipe = pipeline.AdaptPipeline(
        AdaptOptions(
            src=str(src),
            out=str(out),
            feature_mode="auto",
            env_replay=_env_replay(tmp_path),
            llm_client=_FakeLLMClient(review),
        )
    )
    pipe.analyze()
    pipe.plan_build()

    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    assert plan["source"] == "rule"
    assert "definitely-not-a-package" not in plan["install_packages"]
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["llm"]["reason"] == "invalid_output"


class _DiagnosisClient:
    def __init__(self, data):
        from types import SimpleNamespace

        self.config = SimpleNamespace(provider="fake", model="fake-model")
        self.data = data

    def complete_json(self, *args, **kwargs):
        from adapt_agent.llm import LLMResult

        return LLMResult(ok=True, data=self.data, call_id="llm-0009", status="ok")


def _diagnosis(**overrides):
    data = {
        "error_class": "E3",
        "error_class_name": "cmake_option_conflict",
        "evidence": [{"file": "CMakeLists.txt", "line": 12, "text": "CMake Error"}],
        "root_cause": "选项冲突",
        "actions": [{"type": "set_cmake_option", "option": "WITH_XC_DOCS", "value": "OFF"}],
        "confidence": 0.9,
    }
    data.update(overrides)
    return data


def _diagnosis_pipe(tmp_path, action):
    from types import SimpleNamespace

    from adapt_agent.buildsystems.base import BuildPaths
    from adapt_agent.planner import BuildPlan

    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    out = tmp_path / "out"
    pipe = pipeline.AdaptPipeline(
        AdaptOptions(
            src=str(src),
            out=str(out),
            install_deps=True,
            llm_client=_DiagnosisClient(_diagnosis(actions=[action])),
        )
    )
    pipe.profile = SimpleNamespace(cmake_options=[{"name": "WITH_XC_DOCS"}])
    pipe.diff_result = SimpleNamespace(items=[])
    pipe.plan = BuildPlan(
        schema_version=1,
        source="rule",
        feature_mode="auto",
        build_system="cmake",
        generator="Ninja",
        build_type="Release",
        cmake_args=["-DWITH_XC_DOCS=ON"],
        install_packages=[],
    )
    paths = BuildPaths(src, out / "build", out / "stage")
    paths.ensure()
    result = SimpleNamespace(tail="CMake Error at CMakeLists.txt:12", log=str(tmp_path / "none.log"))
    return pipe, paths, result


def test_planner_applies_extra_cmake_args(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    out = tmp_path / "out"
    pipe = pipeline.AdaptPipeline(
        AdaptOptions(
            src=str(src),
            out=str(out),
            feature_mode="full",
            env_replay=_env_replay(tmp_path),
            extra_cmake_args=["-DWITH_COVERAGE=ON"],
        )
    )
    pipe.analyze()
    pipe.plan_build()
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    assert "-DWITH_COVERAGE=ON" in plan["cmake_args"]


def test_finalize_decisions_removes_pending(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    pipe = pipeline.AdaptPipeline(AdaptOptions(src=str(src), out=str(tmp_path / "out")))
    pipe.env = {"apt": {}}
    pipe.decisions = [
        {"action": "escalate", "target": "Unknown", "result": "pending"},
        {"action": "install_package", "target": "not-installed", "result": "pending"},
    ]
    pipe.finalize_decisions()
    assert [d["result"] for d in pipe.decisions] == ["escalated", "skipped"]


def test_diagnose_and_fix_sets_cmake_option(tmp_path):
    pipe, paths, result = _diagnosis_pipe(
        tmp_path, {"type": "set_cmake_option", "option": "WITH_XC_DOCS", "value": "OFF"}
    )
    action, _ = pipe.diagnose_and_fix("configure", result, paths, 0)
    assert action == "configure"
    assert "-DWITH_XC_DOCS=OFF" in pipe.plan.cmake_args
    assert (pipe.out / "diagnosis" / "0001-configure.json").exists()
    decisions = (pipe.out / "decision-log.jsonl").read_text(encoding="utf-8")
    assert "set_cmake_option" in decisions


def test_diagnose_cmake_option_on_non_cmake_project_escalates(tmp_path):
    """Make/Meson/Autotools 项目收到 CMake 修复动作时应转人工，而不是空转。"""
    pipe, paths, result = _diagnosis_pipe(
        tmp_path, {"type": "set_cmake_option", "option": "WITH_XC_DOCS", "value": "OFF"}
    )
    pipe.plan.build_system = "make"

    action, _ = pipe.diagnose_and_fix("configure", result, paths, 0)

    assert action == "escalate"
    assert "-DWITH_XC_DOCS=OFF" not in pipe.plan.cmake_args
    assert "escalated" in (pipe.out / "decision-log.jsonl").read_text(encoding="utf-8")


def test_diagnose_and_fix_installs_package(tmp_path, monkeypatch):
    from types import SimpleNamespace

    pipe, paths, result = _diagnosis_pipe(
        tmp_path, {"type": "install_package", "packages": ["libminizip-dev"]}
    )
    monkeypatch.setattr(pipe, "apt_install", lambda *a, **k: SimpleNamespace(ok=True))
    action, _ = pipe.diagnose_and_fix("configure", result, paths, 0)
    assert action == "configure"
    decisions = (pipe.out / "decision-log.jsonl").read_text(encoding="utf-8")
    assert "libminizip-dev" in decisions


def test_diagnose_and_fix_escalates_invalid_action(tmp_path):
    pipe, paths, result = _diagnosis_pipe(tmp_path, {"type": "run_shell", "command": "rm -rf /"})
    action, _ = pipe.diagnose_and_fix("configure", result, paths, 0)
    assert action == "escalate"
    decisions = (pipe.out / "decision-log.jsonl").read_text(encoding="utf-8")
    assert "escalated" in decisions


def _pipe(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    return pipeline.AdaptPipeline(AdaptOptions(src=str(src), out=str(tmp_path / "out")))


def test_installed_apt_defaults_empty(tmp_path):
    assert _pipe(tmp_path).installed_apt() == set()


def test_installed_apt_reads_env(tmp_path):
    pipe = _pipe(tmp_path)
    pipe.env = {"apt": {"a": "1", "b": "2"}}
    assert pipe.installed_apt() == {"a", "b"}


def test_installed_apt_ignores_malformed(tmp_path):
    pipe = _pipe(tmp_path)
    pipe.env = {"apt": ["x"]}
    assert pipe.installed_apt() == set()


def test_missing_packages_uses_apt_then_name(tmp_path):
    pipe = _pipe(tmp_path)
    pipe.diff_result = SimpleNamespace(
        items=[
            SimpleNamespace(status="missing", apt=["libminizip-dev"], name="Minizip"),
            SimpleNamespace(status="unknown", apt=[], name="Foo"),
            SimpleNamespace(status="ok", apt=["skip"], name="Bar"),
        ]
    )
    assert pipe.missing_packages() == ["Foo", "libminizip-dev"]
