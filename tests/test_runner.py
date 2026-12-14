import sys

from adapt_agent.runner import CommandRunner


def test_runner_writes_log_and_result(tmp_path):
    runner = CommandRunner(tmp_path / "logs", events_path=tmp_path / "events.jsonl")
    result = runner.run(
        [sys.executable, "-c", "print('hello-adapt')"],
        "demo.log",
        timeout=30,
    )
    assert result.ok
    assert result.exit_code == 0
    assert "hello-adapt" in result.tail
    assert (tmp_path / "logs" / "demo.log").exists()
    assert "exit: 0" in (tmp_path / "logs" / "demo.log").read_text(encoding="utf-8")
    assert (tmp_path / "events.jsonl").exists()


def test_runner_keeps_previous_attempt_log(tmp_path):
    runner = CommandRunner(tmp_path / "logs")
    runner.run([sys.executable, "-c", "print('attempt-one')"], "step.log", timeout=30)
    runner.run([sys.executable, "-c", "print('attempt-two')"], "step.log", timeout=30)

    current = (tmp_path / "logs" / "step.log").read_text(encoding="utf-8")
    previous = (tmp_path / "logs" / "step.1.log").read_text(encoding="utf-8")

    assert "attempt-two" in current
    assert "attempt-one" not in current
    assert "attempt-one" in previous


def test_run_capture_forces_c_locale():
    """解析 readelf/ldd/dpkg 输出不能受系统中文 locale 影响。"""
    from adapt_agent.runner import run_capture

    code, out, _ = run_capture(
        [sys.executable, "-c", "import os; print(os.environ.get('LC_ALL'))"],
        timeout=30,
    )
    assert code == 0
    assert out.strip() == "C"


def test_runner_timeout_marks_124(tmp_path):
    runner = CommandRunner(tmp_path / "logs")
    result = runner.run(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        "timeout.log",
        timeout=1,
    )
    assert result.timed_out
    assert result.exit_code == 124
    assert not result.ok
