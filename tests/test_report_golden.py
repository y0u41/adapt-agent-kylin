"""黄金测试：用真实归档证据确认报告渲染的逐字输出没有因为重构而变化。"""

import re
from pathlib import Path

from adapt_agent.adapt_report import render_adapt_report

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "runs" / "2026-12-12-keepassxc-v04" / "full"
GOLDEN = Path(__file__).parent / "fixtures" / "adapt-report-kpxc-v04.md"

TIMESTAMP = re.compile(r"^> 由 `adapt-agent` 自动生成；生成时间 .*$", re.M)


def _normalize(text: str) -> str:
    return TIMESTAMP.sub("> 由 `adapt-agent` 自动生成；生成时间 <时间>。", text)


def test_report_matches_archived_golden_output():
    assert EVIDENCE.is_dir(), "归档证据缺失，无法做黄金对比"
    actual = render_adapt_report(EVIDENCE)
    assert _normalize(actual) == _normalize(GOLDEN.read_text(encoding="utf-8"))


def test_report_chapters_are_eight():
    text = render_adapt_report(EVIDENCE)
    assert len(re.findall(r"(?m)^## \d+\. ", text)) == 8
