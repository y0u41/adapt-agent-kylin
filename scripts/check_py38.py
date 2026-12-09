#!/usr/bin/env python3
"""检查 Python 3.8 兼容性（目标环境是麒麟 V10 自带的 3.8）。

两类问题：
1. 语法：按 3.8 语法解析失败（如 match、海象在新位置等）；
2. 运行时：未启用 `from __future__ import annotations` 却使用 PEP 585/604
   （`list[int]`、`X | None`），在 3.8 运行时会在定义时求值报错。

用法：
    python scripts/check_py38.py
    python scripts/check_py38.py src scripts tests
"""

from __future__ import annotations

import argparse
import ast
import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ["src", "scripts", "tests"]
PEP585 = {"list", "dict", "set", "tuple", "frozenset", "type"}
PEP604 = re.compile(r"(->\s*[^:\n]+?\|)|(:\s*[A-Za-z_][\w\.\[\], ]*?\|\s*(?:None|[A-Z]))")


def _has_future(text: str) -> bool:
    return bool(re.search(r"^from __future__ import annotations", text, re.M))


def _pep585_hits(text: str) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError):
        return hits
    for index, token in enumerate(tokens[:-1]):
        if token.type != tokenize.NAME or token.string not in PEP585:
            continue
        nxt = tokens[index + 1]
        if nxt.type == tokenize.OP and nxt.string == "[":
            hits.append((token.start[0], token.string))
    return hits


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    text = path.read_text(encoding="utf-8", errors="ignore")
    try:
        ast.parse(text, filename=str(path), feature_version=(3, 8))
    except SyntaxError as exc:
        problems.append("语法不兼容 3.8：第 %s 行 %s" % (exc.lineno, exc.msg))
        return problems

    if not _has_future(text):
        for line, name in _pep585_hits(text):
            problems.append("第 %d 行使用 %s[...]，且未启用 annotations future" % (line, name))
        for match in PEP604.finditer(text):
            line = text[: match.start()].count("\n") + 1
            problems.append("第 %d 行疑似 PEP 604 联合类型，且未启用 annotations future" % line)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Python 3.8 兼容性检查")
    parser.add_argument("paths", nargs="*", default=TARGETS)
    args = parser.parse_args(argv)

    targets = [ROOT / item for item in args.paths]
    files: list[Path] = []
    for target in targets:
        if target.is_dir():
            files.extend(sorted(target.rglob("*.py")))
        elif target.suffix == ".py":
            files.append(target)
    files = [path for path in files if "__pycache__" not in path.parts]

    failures = 0
    for path in files:
        problems = check_file(path)
        if problems:
            failures += 1
            print(path.relative_to(ROOT))
            for item in problems:
                print("  - " + item)

    print("检查 %d 个文件，%d 个有问题" % (len(files), failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
