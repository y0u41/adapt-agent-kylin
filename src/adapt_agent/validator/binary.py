"""二进制版本探测：优先主程序，失败回退同目录 `<name>-cli`。

GUI 程序在无会话环境可能被 FDO/DBus 初始化卡住，因此统一：
- 设置 offscreen / 无效 DBus 地址；
- 超时 10 秒；
- 主程序无输出时尝试 CLI 版本。
"""

from __future__ import annotations

import os
from pathlib import Path

from ..runner import run_capture


def detect_binary_version(main_path: Path) -> tuple[str, str]:
    cli_path = main_path.parent / (main_path.name + "-cli")
    candidates = [main_path, cli_path]
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent",
        "XDG_RUNTIME_DIR": os.environ.get("XDG_RUNTIME_DIR", "/tmp"),
    }
    errors: list[str] = []
    for exe in candidates:
        if not exe.exists():
            continue
        code, out, err = run_capture([str(exe), "--version"], timeout=10, env=env)
        text = (out or "").strip()
        if text:
            first = text.splitlines()[0].strip()
            if first:
                return first, ""
        errors.append("%s exit=%s %s" % (exe.name, code, (err or "").strip()[:160]))
    return "", "；".join(errors)
