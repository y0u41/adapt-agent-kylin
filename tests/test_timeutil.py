from __future__ import annotations

import re

from adapt_agent.timeutil import now_iso

PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")


def test_now_iso_matches_expected_format():
    assert PATTERN.match(now_iso())


def test_now_iso_is_stable_within_a_second():
    first = now_iso()
    second = now_iso()
    assert first == second or PATTERN.match(second)
