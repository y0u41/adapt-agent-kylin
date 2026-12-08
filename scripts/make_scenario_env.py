#!/usr/bin/env python3
"""生成受控场景用的环境快照（不修改真实系统）。

用法：
    python3 scripts/make_scenario_env.py --name missing-qt5 --drop qtbase5-dev --out scenario.json
    python3 scripts/make_scenario_env.py --base env-snapshot.json --drop libminizip-dev --out s.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "src", ROOT):
    if (candidate / "adapt_agent").is_dir():
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        break

from adapt_agent.prober import probe  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成受控场景 env-snapshot")
    parser.add_argument("--base", help="已有 env-snapshot.json；不传则探测本机")
    parser.add_argument("--drop", action="append", default=[], help="从 apt 中移除的包，可重复")
    parser.add_argument("--name", default="scenario", help="场景名")
    parser.add_argument("--out", required=True, help="输出 JSON")
    args = parser.parse_args(argv)

    if args.base:
        env = json.loads(Path(args.base).read_text(encoding="utf-8"))
    else:
        env = probe().to_dict()

    apt = env.setdefault("apt", {})
    dropped = []
    for pkg in args.drop:
        if pkg in apt:
            apt.pop(pkg)
            dropped.append(pkg)
        else:
            dropped.append(pkg + "（原本未安装）")

    env.setdefault("warnings", []).append(
        "受控场景 %s：从快照移除 %s；真实系统未改动" % (args.name, ", ".join(args.drop) or "无")
    )
    env["scenario"] = {
        "name": args.name,
        "dropped": args.drop,
        "base": args.base or "probe",
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")
    print("写出 %s" % out)
    print("移除: %s" % ("、".join(dropped) if dropped else "无"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
