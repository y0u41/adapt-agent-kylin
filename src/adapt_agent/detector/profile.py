"""源码感知：包装 profiler，保证 detector 层是唯一入口。"""

from __future__ import annotations

from pathlib import Path

from ..profiler import RepoProfile, profile_repo


def scan_source(src: Path | str) -> RepoProfile:
    return profile_repo(str(src))
