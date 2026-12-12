from adapt_agent.analysis_report import _os_pretty


def test_os_pretty_prefers_pretty_name():
    text = 'NAME="Kylin"\nPRETTY_NAME="Kylin V10 SP1"\nID=kylin\n'
    assert _os_pretty(text) == "Kylin V10 SP1"


def test_os_pretty_falls_back_to_first_line():
    assert _os_pretty("Kylin V10 SP1\n") == "Kylin V10 SP1"


def test_os_pretty_handles_empty():
    assert _os_pretty("") == "unknown"
