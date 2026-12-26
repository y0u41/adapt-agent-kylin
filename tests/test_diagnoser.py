import json

from adapt_agent.diagnoser import Diagnoser, save_diagnosis
from adapt_agent.agent import _diagnosis_attempts
from adapt_agent.llm import LLMResult


class _FakeClient:
    def __init__(self, data=None, ok=True, status="ok"):
        self.data = data
        self.ok = ok
        self.status = status

    def complete_json(self, *args, **kwargs):
        return LLMResult(
            ok=self.ok,
            data=self.data,
            status=self.status,
            call_id="llm-0001",
            latency_ms=12,
        )


def _diagnosis(**overrides):
    data = {
        "error_class": "E1",
        "error_class_name": "missing_system_package",
        "evidence": [{"file": "CMakeLists.txt", "line": 12, "text": "Could NOT find Qt5"}],
        "root_cause": "缺少 Qt5 开发包",
        "actions": [{"type": "install_package", "packages": ["qtbase5-dev"]}],
        "confidence": 0.9,
    }
    data.update(overrides)
    return data


def test_diagnoser_accepts_valid_output():
    diagnoser = Diagnoser(_FakeClient(_diagnosis()))
    result = diagnoser.diagnose(
        phase="configure",
        error_text="CMake Error at CMakeLists.txt:12\nCould NOT find Qt5",
        options=["WITH_XC_X11"],
        allowed_packages={"qtbase5-dev"},
    )
    assert result.ok is True
    assert result.data["error_class"] == "E1"
    assert result.context["error"]["excerpt"]


def test_diagnoser_rejects_unknown_package():
    diagnoser = Diagnoser(_FakeClient(_diagnosis(
        actions=[{"type": "install_package", "packages": ["evil-package"]}]
    )))
    result = diagnoser.diagnose(
        phase="configure",
        error_text="Could NOT find Qt5",
        options=["WITH_XC_X11"],
        allowed_packages={"qtbase5-dev"},
    )
    assert result.ok is False
    assert result.status == "invalid_output"
    assert any("包名不在允许集合" in p for p in result.problems)


def test_diagnoser_failure_returns_context(tmp_path):
    diagnoser = Diagnoser(_FakeClient(ok=False, status="timeout"))
    result = diagnoser.diagnose(
        phase="build",
        error_text="fatal error: missing.h: No such file or directory",
        options=[],
        allowed_packages=set(),
    )
    assert result.ok is False
    assert result.status == "timeout"
    path = save_diagnosis(tmp_path / "diagnosis", 1, "build", result)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["ok"] is False
    assert payload["phase"] == "build"
    assert payload["context"]["error"]["excerpt"]


def test_diagnoser_anchors_missing_or_string_evidence_lines():
    data = _diagnosis(
        evidence=[
            {"file": "CMakeLists.txt", "text": "Could NOT find Qt5"},
            {"file": "CMakeLists.txt", "line": "13", "text": "CMake Error at CMakeLists.txt:13"},
        ]
    )
    result = Diagnoser(_FakeClient(data)).diagnose(
        phase="configure",
        error_text="CMake Error at CMakeLists.txt:13\nCould NOT find Qt5",
        options=[],
        allowed_packages={"qtbase5-dev"},
    )
    assert result.ok is True
    assert result.data["evidence"][0]["line"] >= 1
    assert result.data["evidence"][1]["line"] == 13


def test_diagnosis_attempts_exclude_bootstrap_and_plan():
    rows = [
        {"phase": "bootstrap", "action": "install_package", "target": "libminizip-dev", "result": "ok"},
        {"phase": "plan", "action": "set_cmake_option", "target": "WITH_XC_KEESHARE=ON", "result": "ok"},
        {"phase": "diagnose", "action": "install_package", "target": "libminizip-dev", "result": "skipped"},
    ]
    assert _diagnosis_attempts(rows) == [rows[2]]
