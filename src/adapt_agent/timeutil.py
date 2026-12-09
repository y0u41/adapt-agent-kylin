"""统一时间戳：本地时区 ISO 8601，精确到秒。

所有落盘时间（state、decision-log、audit、manifest）都走这里，避免各模块
各写一份 `datetime.now().astimezone().isoformat(...)` 导致格式漂移。
"""

from __future__ import annotations

from datetime import datetime


def now_iso() -> str:
    """返回形如 `2026-12-09T10:33:37+08:00` 的时间戳。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")
