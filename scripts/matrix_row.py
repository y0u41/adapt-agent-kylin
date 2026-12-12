"""把单个项目的运行结果写进发布轮汇总表。

单独成文件而不是 heredoc：麒麟 KYSEC 会拦截 `python3 -`（从标准输入执行脚本）。

用法：
    python3 scripts/matrix_row.py <bootstrap_dir> <out_dir> <name> <summary.md> <boot_rc> <adapt_rc>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 6:
        print(__doc__)
        return 2
    boot_dir, out_dir, name, summary, boot_rc, adapt_rc = args
    boot = _load(Path(boot_dir) / "bootstrap.json")
    state = _load(Path(out_dir) / "state.json")
    profile = _load(Path(out_dir) / "software-profile.json")

    deb = state.get("deb", {})
    verify = _load(Path(out_dir) / "verify.json")
    completeness = profile.get("completeness_v2", {})
    core = completeness.get("core", {})
    gui = completeness.get("gui", {})
    profile_text = "-"
    if core:
        profile_text = "核心 %s/%s" % (core.get("passed", 0), core.get("total", 0))
        if gui.get("applicable"):
            profile_text += " + GUI %s/%s" % (gui.get("passed", 0), gui.get("total", 0))
    depends = str(deb.get("fields", {}).get("Depends", ""))
    dep_count = len(depends.split(",")) if depends else 0
    install = "ok" if verify.get("install_ok") else ("skip" if verify.get("install_skipped") else "fail")

    row = "| %s | %s | %s | %s | %s | %s | %s |" % (
        name,
        "ok" if boot.get("ready") else "fail(%s)" % boot_rc,
        state.get("status", "missing"),
        Path(deb.get("path", "")).name or "-",
        install,
        dep_count,
        profile_text,
    )
    with open(summary, "a", encoding="utf-8") as fh:
        fh.write(row + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
