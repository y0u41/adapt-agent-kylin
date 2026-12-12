"""安装冒烟（validator.verify）的行为：安装失败必须让阶段失败，并留下决策记录。"""

import importlib
import json
from types import SimpleNamespace

import pytest

verify_stage = importlib.import_module("adapt_agent.validator.verify")


class FakeRunner:
    def __init__(self, exit_code: int = 0):
        self.exit_code = exit_code
        self.calls = []

    def run(self, cmd, log_name, cwd=None, timeout=None, env=None):
        self.calls.append(cmd)
        return SimpleNamespace(ok=self.exit_code == 0, exit_code=self.exit_code, log=log_name)


class FakePipe:
    def __init__(self, tmp_path, exit_code=0, install_deb=True):
        self.out = tmp_path
        self.opt = SimpleNamespace(verify=True, install_deb=install_deb)
        self.state = {"deb": {"path": str(tmp_path / "dist" / "demo_1.0.deb"), "main_binary": ""}}
        self.runner = FakeRunner(exit_code)
        self.marks = []
        self.decisions = []
        (tmp_path / "dist").mkdir()
        (tmp_path / "dist" / "demo_1.0.deb").write_bytes(b"")
        (tmp_path / "artifacts.json").write_text(json.dumps({"items": []}), encoding="utf-8")

    def mark(self, name, status, **extra):
        self.marks.append((name, status))

    def record_decision(self, action, target, rationale, expected, **extra):
        self.decisions.append((action, extra.get("result")))

    def save_state(self):
        pass


@pytest.fixture(autouse=True)
def _no_desktop_check(monkeypatch):
    monkeypatch.setattr(verify_stage, "ldd_missing", lambda path: [])
    monkeypatch.setattr(verify_stage, "deb_fields", lambda path: {"Package": "demo"})
    monkeypatch.setattr(verify_stage, "which", lambda name: None)


def test_install_success_marks_verify_ok(tmp_path):
    pipe = FakePipe(tmp_path, exit_code=0)

    verify_stage.smoke_test(pipe)

    assert pipe.marks == [("verify", "ok")]
    assert pipe.decisions == [("install_deb", "ok")]


def test_install_failure_fails_the_phase(tmp_path):
    pipe = FakePipe(tmp_path, exit_code=1)

    with pytest.raises(RuntimeError, match="安装冒烟失败"):
        verify_stage.smoke_test(pipe)

    assert pipe.marks == [("verify", "fail")]
    assert pipe.decisions == [("install_deb", "fail")]
    result = json.loads((tmp_path / "verify.json").read_text(encoding="utf-8"))
    assert result["install_ok"] is False


def test_skipped_install_does_not_fail(tmp_path):
    pipe = FakePipe(tmp_path, exit_code=1, install_deb=False)

    verify_stage.smoke_test(pipe)

    assert pipe.marks == [("verify", "ok")]
    assert pipe.decisions == []
