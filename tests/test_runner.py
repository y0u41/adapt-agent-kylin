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
