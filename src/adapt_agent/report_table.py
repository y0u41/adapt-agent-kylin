"""报告表格渲染：8 章报告和分析报告共用同一份实现。"""

from __future__ import annotations

from typing import Sequence


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    empty: str | None = "（无）",
) -> str:
    if not rows and empty is not None:
        return empty + "\n"
    lines = ["| " + " | ".join(str(h) for h in headers) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        lines.append(
            "| " + " | ".join(str(cell).replace("|", "\\|").replace("\n", " ").strip() for cell in row) + " |"
        )
    return "\n".join(lines) + "\n"
