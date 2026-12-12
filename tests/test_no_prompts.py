import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "adapt_agent"


def test_no_interactive_prompts_in_tool_code():
    """无人值守是可审计事实：工具源码不应出现 input()/getpass() 调用。"""
    offenders = []
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8", errors="replace")
        if re.search(r"(?<!\w)input\s*\(", text) or "getpass." in text:
            offenders.append(path.relative_to(SRC).as_posix())

    assert offenders == []
