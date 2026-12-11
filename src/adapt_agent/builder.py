"""配置 / 编译 / 安装：只负责执行与结果采集，不做决策。

决策（装包、关特性、降并发）在 pipeline / fixer 中完成。
具体命令由 `buildsystems/` 适配器提供；本模块保留通用日志分析工具。
"""

from __future__ import annotations

import re
from pathlib import Path

from .buildsystems.base import BuildPaths
from .buildsystems.cmake import CmakeAdapter
from .runner import CommandResult, CommandRunner

OOM_MARKERS = (
    "out of memory",
    "virtual memory exhausted",
    "cc1plus: out of memory",
    "c++: fatal error: killed",
    "internal compiler error: killed",
    "killed signal terminated program",
    "cannot allocate memory",
)

ERROR_PATTERNS = (
    re.compile(r"^CMake Error at .*", re.M),
    re.compile(r"^Could NOT find .*", re.M),
    re.compile(r"^Could not find .*", re.M),
    re.compile(r"^\s*-- Configuring incomplete.*", re.M),
    re.compile(r"^.*fatal error: .*", re.M),
    re.compile(r"^.*error: .*", re.M),
    re.compile(r"^.*undefined reference to .*", re.M),
    re.compile(r"^.*cannot find -l.*", re.M),
    re.compile(r"^.*No such file or directory.*", re.M),
)


def configure(
    paths: BuildPaths,
    cmake_args: list[str],
    runner: CommandRunner,
    timeout: int = 300,
    env: dict | None = None,
) -> CommandResult:
    return CmakeAdapter().configure(paths, cmake_args, runner, timeout=timeout, env=env)


def build(
    paths: BuildPaths,
    runner: CommandRunner,
    jobs: int = 2,
    timeout: int = 7200,
    target: str | None = None,
    env: dict | None = None,
) -> CommandResult:
    return CmakeAdapter().build(
        paths, runner, jobs=jobs, timeout=timeout, target=target, env=env
    )


def install(
    paths: BuildPaths,
    runner: CommandRunner,
    prefix: str = "/usr",
    timeout: int = 300,
    env: dict | None = None,
) -> CommandResult:
    """安装到 DESTDIR 暂存目录，不污染目标系统。"""
    return CmakeAdapter().install(paths, runner, prefix=prefix, timeout=timeout, env=env)


def is_oom(result: CommandResult) -> bool:
    text = (result.tail or "").lower()
    if any(marker in text for marker in OOM_MARKERS):
        return True
    # 日志尾部可能只有最后几行，再扫一次完整日志的前后段
    try:
        with open(result.log, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 200_000))
            data = fh.read().decode("utf-8", errors="replace").lower()
    except OSError:
        return False
    return any(marker in data for marker in OOM_MARKERS)


def first_errors(result: CommandResult, limit: int = 5) -> list[str]:
    """从日志里抽取首批错误行，供诊断与报告引用。"""
    text = result.tail or ""
    found: list[str] = []
    for pattern in ERROR_PATTERNS:
        for match in pattern.finditer(text):
            line = match.group(0).strip()
            if line and line not in found:
                found.append(line)
            if len(found) >= limit:
                return found
    return found


def summarize_failure(result: CommandResult) -> dict:
    return {
        "exit_code": result.exit_code,
        "timed_out": result.timed_out,
        "duration_s": result.duration_s,
        "log": result.log,
        "oom": is_oom(result),
        "errors": first_errors(result),
    }
