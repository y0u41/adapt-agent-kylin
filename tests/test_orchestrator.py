from pathlib import Path
from types import SimpleNamespace

from adapt_agent.buildsystems.cmake import CmakeAdapter
from adapt_agent.orchestrator import build as build_step
from adapt_agent.runner import CommandResult


class FakeRunner:
    def __init__(self):
        self.calls = []

    def run(self, cmd, log_name, cwd=None, timeout=None, env=None):
        self.calls.append(cmd)
        return CommandResult(
            cmd=cmd, cwd="", log=log_name, exit_code=0, duration_s=0.1, tail=""
        )


class FakePipe:
    def __init__(self, tmp_path: Path):
        self.src = tmp_path / "src"
        self.out = tmp_path / "out"
        self.src.mkdir(parents=True)
        self.out.mkdir(parents=True)
        self.runner = FakeRunner()
        self.opt = SimpleNamespace(
            fresh=True,
            jobs=3,
            configure_timeout=10,
            build_timeout=10,
            install_timeout=10,
            max_repairs=3,
            install_deps=False,
            no_rule_repair=True,
        )
        self.plan = SimpleNamespace(cmake_args=["-G", "Ninja"])
        self.marks = []

    def mark(self, name, status, **kwargs):
        self.marks.append((name, status))


def test_configure_build_install_use_adapter(tmp_path):
    pipe = FakePipe(tmp_path)
    adapter = CmakeAdapter()

    build_step.configure(pipe, adapter)
    build_step.build(pipe, adapter)
    build_step.install_stage(pipe, adapter)

    assert pipe.marks == [
        ("configure", "ok"),
        ("build", "ok"),
        ("install-stage", "ok"),
    ]
    assert pipe.runner.calls[0][:4] == ["cmake", "-S", str(pipe.src), "-B"]
    assert pipe.runner.calls[1][:3] == ["cmake", "--build", str(pipe.out / "build")]
    assert pipe.runner.calls[1][-2:] == ["--parallel", "3"]
    assert pipe.runner.calls[2][:3] == ["cmake", "--install", str(pipe.out / "build")]
    assert (pipe.out / "stage").is_dir()
