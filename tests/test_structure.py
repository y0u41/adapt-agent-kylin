"""防膨胀门禁：结构规则用测试固定，改坏了立刻红灯。"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "adapt_agent"

# 单体上限：报告渲染、命令重试这类内聚函数实测 88 行以内；新代码按 80 行要求。
MAX_FUNCTION_LINES = 90
MAX_MODULE_LINES = 850


def _modules() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def test_subprocess_is_only_used_in_runner():
    for path in _modules():
        if path.name == "runner.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(a.name == "subprocess" for a in node.names):
                raise AssertionError("%s 直接 import subprocess" % path.name)
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "subprocess"
            ):
                raise AssertionError("%s 直接调用 subprocess" % path.name)


def test_layers_do_not_reach_into_pipeline_privates():
    pattern = re.compile(r"\b(?:pipe|ctx|pipeline)\._[a-z]\w*")
    for path in _modules():
        if path.name == "pipeline.py":
            continue
        hits = pattern.findall(path.read_text(encoding="utf-8"))
        assert not hits, "%s 访问了 pipeline 的私有成员：%s" % (path.name, hits)


def test_functions_are_short():
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = node.end_lineno - node.lineno + 1
                assert length <= MAX_FUNCTION_LINES, "%s:%s 函数 %s 有 %d 行" % (
                    path.name, node.lineno, node.name, length
                )


def test_modules_are_bounded():
    for path in _modules():
        length = len(path.read_text(encoding="utf-8").splitlines())
        assert length <= MAX_MODULE_LINES, "%s 有 %d 行" % (path.name, length)


def test_package_names_live_only_in_the_kb():
    """包名一旦散落到代码里，就会出现第二份需要同步的知识库。"""
    literal = re.compile(r"[\"'](?:lib[a-z0-9.+-]+-dev|qtbase5[a-z-]*|qttools5[a-z-]*)[\"']")
    for path in _modules():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not literal.search(line), "%s:%d 写死了包名" % (path.name, lineno)


def test_top_level_symbol_names_are_unique():
    owners: dict[str, str] = {}
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.name.startswith("__"):
                continue
            assert node.name not in owners, "%s 与 %s 都定义了 %s" % (
                owners.get(node.name),
                path.name,
                node.name,
            )
            owners[node.name] = path.name
