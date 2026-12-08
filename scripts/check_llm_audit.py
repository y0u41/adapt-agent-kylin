#!/usr/bin/env python3
"""扫描 LLM 审计，确认没有源码、绝对路径、密钥等敏感内容。

用法：
    python scripts/check_llm_audit.py <out>/audit/llm-calls.jsonl
    python scripts/check_llm_audit.py <out>

退出码：0 通过；1 发现问题；2 文件缺失/参数错误。
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

MAX_PREVIEW = 1200
ALLOWED_STATUS = {"ok", "timeout", "invalid_json", "http_error", "transport_error", "skipped", "budget_exceeded"}

FORBIDDEN = [
    ("absolute_posix", re.compile(r"/(?:home|data|usr/src|opt|root)/")),
    ("absolute_windows", re.compile(r"[A-Za-z]:\\\\")),
    ("source_include", re.compile(r"^\s*#\s*include\s*[<\"]", re.M)),
    ("source_main", re.compile(r"\bint\s+main\s*\(", re.M)),
    ("source_template", re.compile(r"\btemplate\s*<", re.M)),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.I)),
    ("secret_key", re.compile(r"(api[_-]?key|secret[_-]?key)\s*[:=]", re.I)),
]


def load_rows(path: Path) -> list[dict]:
    rows: list[dict] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError("第 %d 行不是 JSON: %s" % (lineno, exc))
    return rows


def check_rows(rows: list[dict], api_key: str = "") -> list[str]:
    problems: list[str] = []
    for idx, row in enumerate(rows, 1):
        prefix = "第 %d 条(%s)" % (idx, row.get("call_id", ""))
        status = row.get("status", "")
        if status not in ALLOWED_STATUS:
            problems.append("%s 状态非法: %s" % (prefix, status))
        preview = str(row.get("request_preview", ""))
        if len(preview) > MAX_PREVIEW + 100:
            problems.append("%s request_preview 过长: %d" % (prefix, len(preview)))
        if not row.get("model"):
            problems.append("%s 缺少 model" % prefix)
        if api_key and api_key in preview:
            problems.append("%s 预览包含 API key" % prefix)
        for name, pattern in FORBIDDEN:
            if pattern.search(preview):
                problems.append("%s 命中敏感规则: %s" % (prefix, name))
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("用法: check_llm_audit.py <audit.jsonl|out>", file=sys.stderr)
        return 2
    target = Path(args[0])
    path = target / "audit" / "llm-calls.jsonl" if target.is_dir() else target
    if not path.exists():
        print("找不到审计文件: %s" % path, file=sys.stderr)
        return 2
    try:
        rows = load_rows(path)
    except ValueError as exc:
        print("审计解析失败: %s" % exc, file=sys.stderr)
        return 1
    problems = check_rows(rows, os.environ.get("ADAPT_LLM_API_KEY", ""))
    summary = {
        "path": str(path),
        "calls": len(rows),
        "ok": not problems,
        "problems": problems,
        "models": sorted({r.get("model", "") for r in rows if r.get("model")}),
        "statuses": sorted({r.get("status", "") for r in rows}),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
