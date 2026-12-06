from pathlib import Path

from adapt_agent.builder import first_errors, is_oom
from adapt_agent.runner import CommandResult


def _result(tmp_path: Path, text: str) -> CommandResult:
    log = tmp_path / "build.log"
    log.write_text(text, encoding="utf-8")
    return CommandResult(
        cmd=["cmake", "--build", "build"],
        cwd=str(tmp_path),
        log=str(log),
        exit_code=1,
        duration_s=1.0,
        tail=text,
    )


def test_is_oom(tmp_path):
    result = _result(tmp_path, "c++: fatal error: Killed signal terminated program cc1plus\n")
    assert is_oom(result)


def test_not_oom(tmp_path):
    result = _result(tmp_path, "CMake Error at CMakeLists.txt:10 (find_package):\n")
    assert not is_oom(result)


def test_first_errors(tmp_path):
    text = (
        "CMake Error at CMakeLists.txt:479 (find_package):\n"
        '  Could not find a package configuration file provided by "Qt5"\n'
        "  -- Configuring incomplete, errors occurred!\n"
    )
    errors = first_errors(_result(tmp_path, text))
    assert any("CMake Error at CMakeLists.txt:479" in e for e in errors)
    assert any("Configuring incomplete" in e for e in errors)
