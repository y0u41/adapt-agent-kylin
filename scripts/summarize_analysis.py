#!/usr/bin/env python3
"""分析模式的结果摘要。

原先这些输出写在 run.sh 的 heredoc 里，但麒麟的 kysec 会拦截 `python3 - <<EOF`，
因此改为独立脚本，命令行参数只传目录。

用法：
    python scripts/summarize_analysis.py <out>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def summarize(out: Path) -> list[str]:
    summary = json.loads((out / "deps-diff.json").read_text(encoding="utf-8"))["summary"]
    log = out / "decision-log.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    count = sum(1 for line in lines if line.strip())
    return [
        "阻塞=%d 未知=%d 可选=%d" % (summary["blocking"], summary["unknown"], summary["optional"]),
        "决策五元组=%d 条（result=pending）" % count,
        "报告=%s" % (out / "report.md").resolve(),
        "产物目录=%s" % out.resolve(),
    ]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("用法: summarize_analysis.py <out>", file=sys.stderr)
        return 2
    for line in summarize(Path(args[0])):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
