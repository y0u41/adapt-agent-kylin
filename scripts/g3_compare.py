#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G3：同一快照两次运行的语义一致性比对。

用法：
    python3 g3_compare.py --run1 ~/work/g3/run1 --run2 ~/work/g3/run2 [--out ~/work/g3/compare]

设计依据（docs/decisions.md ADR-0006）：
    可复现 = 语义一致，不承诺二进制/日志字节一致。
    因此本脚本只比对"结构化字段"，不比对原始日志文本。

run 目录约定（缺文件不算错，标 SKIP）：

    deps-diff.json       必需  adapt-agent 差异建模输出（决策序列来源）
    env-snapshot.json    必需  环境指纹
    configure-ok.log     必需  配置通过路径日志
    configure-ok.exit    必需  该路径退出码
    configure-ok.elapsed 可选  耗时（秒）
    configure-cov.log    必需  配置失败路径日志（场景 C）
    configure-cov.exit   必需
    cache-ok.txt         可选  CMakeCache 关键项（grep '^WITH_' 等）
    targets-ok.txt       可选  ninja -t targets 目标清单
    ldd.txt / files.txt  可选  仅完整构建后才有

退出码：0 = 无 FAIL；1 = 存在 FAIL；2 = 输入不完整。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

WATCH_PACKAGES = [
    "cmake",
    "gcc",
    "g++",
    "ninja-build",
    "pkg-config",
    "qtbase5-dev",
    "libbotan-2-dev",
    "libminizip-dev",
    "zlib1g-dev",
    "libargon2-dev",
    "libgcrypt20-dev",
    "libqrencode-dev",
]

ERROR_AT_RE = re.compile(r"CMake Error at ([^\s:]+):(\d+)")

PASS, FAIL, SKIP, INFO = "PASS", "FAIL", "SKIP", "INFO"


def read_text(path: Path) -> str | None:
    try:
        # utf-8-sig：容忍 Windows 侧编辑留下的 BOM
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


def read_json(path: Path) -> dict | None:
    text = read_text(path)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def first_error_location(log: str) -> str | None:
    found = ERROR_AT_RE.search(log or "")
    if not found:
        return None
    return "%s:%s" % (found.group(1), found.group(2))


def decision_sequence(diff: dict) -> list[tuple[str, str]]:
    return [(str(i.get("name")), str(i.get("status"))) for i in diff.get("items", [])]


def dependency_versions(diff: dict) -> dict:
    out = {}
    for item in diff.get("items", []):
        installed = item.get("installed") or {}
        if installed:
            out[str(item.get("name"))] = {k: str(v) for k, v in sorted(installed.items())}
    return out


def env_fingerprint(env: dict) -> dict:
    toolchain = {k: v for k, v in (env.get("toolchain") or {}).items() if v}
    return {
        "os_release": env.get("os_release"),
        "kernel": env.get("kernel"),
        "toolchain": dict(sorted(toolchain.items())),
    }


def watched_packages(env: dict) -> dict:
    apt = env.get("apt") or {}
    return {name: apt[name] for name in WATCH_PACKAGES if name in apt}


def diff_keys(left: dict, right: dict) -> list[str]:
    keys = sorted(set(left) | set(right))
    return [k for k in keys if left.get(k) != right.get(k)]


def as_table(mapping: dict) -> str:
    return "；".join("%s=%s" % (k, v) for k, v in mapping.items()) or "（空）"


def build_checks(run1: Path, run2: Path) -> list[dict]:
    checks = []

    def add(name, verdict, detail):
        checks.append({"item": name, "verdict": verdict, "detail": detail})

    diff1, diff2 = read_json(run1 / "deps-diff.json"), read_json(run2 / "deps-diff.json")
    env1, env2 = read_json(run1 / "env-snapshot.json"), read_json(run2 / "env-snapshot.json")

    # 1) 环境指纹
    if env1 and env2:
        f1, f2 = env_fingerprint(env1), env_fingerprint(env2)
        if f1 == f2:
            add("环境指纹（OS/内核/工具链）", PASS,
                "kernel=%s；%s" % (f1["kernel"], as_table(f1["toolchain"])))
        else:
            add("环境指纹（OS/内核/工具链）", FAIL,
                "不一致：%s" % "、".join(diff_keys(f1, f2)))
    else:
        add("环境指纹（OS/内核/工具链）", SKIP, "缺少 env-snapshot.json")

    # 2) 关键包版本
    if env1 and env2:
        p1, p2 = watched_packages(env1), watched_packages(env2)
        if p1 == p2:
            add("关键包版本（%d 个）" % len(p1), PASS, as_table(p1))
        else:
            add("关键包版本", FAIL, "不一致：%s" % "、".join(diff_keys(p1, p2)))
    else:
        add("关键包版本", SKIP, "缺少 env-snapshot.json")

    # 3) 依赖决策序列
    if diff1 and diff2:
        s1, s2 = decision_sequence(diff1), decision_sequence(diff2)
        if s1 == s2:
            head = "、".join("%s:%s" % pair for pair in s1[:6])
            add("依赖决策序列（%d 项）" % len(s1), PASS, head + ("……" if len(s1) > 6 else ""))
        else:
            bad = [i for i, (a, b) in enumerate(zip(s1, s2)) if a != b][:8]
            detail = "首个差异位置 %s；run1=%s run2=%s" % (
                bad[0] + 1 if bad else "长度不同",
                s1[bad[0]] if bad else s1,
                s2[bad[0]] if bad else s2,
            )
            add("依赖决策序列", FAIL, detail)

        # 4) 汇总
        m1, m2 = diff1.get("summary") or {}, diff2.get("summary") or {}
        if m1 == m2:
            add("差异汇总（blocking/unknown/optional）", PASS, as_table(
                {k: m1.get(k) for k in ("required_ok", "missing", "unknown", "optional", "blocking")}))
        else:
            add("差异汇总", FAIL, "不一致：%s" % "、".join(diff_keys(m1, m2)))

        # 5) 依赖版本明细
        v1, v2 = dependency_versions(diff1), dependency_versions(diff2)
        if v1 == v2:
            add("依赖版本明细（%d 项）" % len(v1), PASS, as_table(
                {k: " / ".join(v.values()) for k, v in list(v1.items())[:6]}))
        else:
            add("依赖版本明细", FAIL, "不一致：%s" % "、".join(diff_keys(v1, v2)))
    else:
        add("依赖决策序列", SKIP, "缺少 deps-diff.json")
        add("差异汇总", SKIP, "缺少 deps-diff.json")
        add("依赖版本明细", SKIP, "缺少 deps-diff.json")

    # 6) 配置通过路径
    ok1, ok2 = read_text(run1 / "configure-ok.log"), read_text(run2 / "configure-ok.log")
    e1 = (read_text(run1 / "configure-ok.exit") or "").strip()
    e2 = (read_text(run2 / "configure-ok.exit") or "").strip()
    if ok1 is not None and ok2 is not None:
        generated = ("Generating done" in ok1) == ("Generating done" in ok2)
        if e1 == e2 == "0" and generated and "Generating done" in ok1:
            add("配置通过路径（configure-ok）", PASS, "两次 EXIT=0，均生成 Generating done")
        else:
            add("配置通过路径（configure-ok）", FAIL,
                "EXIT run1=%s run2=%s；Generating done 一致=%s" % (e1 or "?", e2 or "?", generated))
    else:
        add("配置通过路径（configure-ok）", SKIP, "缺少 configure-ok.log")

    # 7) 配置失败路径（场景 C）
    cov1, cov2 = read_text(run1 / "configure-cov.log"), read_text(run2 / "configure-cov.log")
    c1 = (read_text(run1 / "configure-cov.exit") or "").strip()
    c2 = (read_text(run2 / "configure-cov.exit") or "").strip()
    if cov1 is not None and cov2 is not None:
        loc1, loc2 = first_error_location(cov1), first_error_location(cov2)
        same_text = ("gcovr not found" in cov1) == ("gcovr not found" in cov2)
        if c1 == c2 == "1" and loc1 is not None and loc1 == loc2 and same_text:
            add("配置失败路径（configure-cov）", PASS, "两次 EXIT=1，首错位置均为 %s" % loc1)
        else:
            add("配置失败路径（configure-cov）", FAIL,
                "EXIT run1=%s run2=%s；首错 run1=%s run2=%s" % (c1 or "?", c2 or "?", loc1, loc2))
    else:
        add("配置失败路径（configure-cov）", SKIP, "缺少 configure-cov.log")

    # 8) CMake 缓存关键项
    ca1, ca2 = read_text(run1 / "cache-ok.txt"), read_text(run2 / "cache-ok.txt")
    if ca1 is not None and ca2 is not None:
        l1, l2 = sorted(ca1.splitlines()), sorted(ca2.splitlines())
        if l1 == l2:
            add("CMake 缓存关键项（%d 行）" % len(l1), PASS, "WITH_* / 编译器 / 构建类型均一致")
        else:
            only1 = [x for x in l1 if x not in l2][:4]
            only2 = [x for x in l2 if x not in l1][:4]
            add("CMake 缓存关键项", FAIL, "run1 独有 %s；run2 独有 %s" % (only1, only2))
    else:
        add("CMake 缓存关键项", SKIP, "缺少 cache-ok.txt")

    # 9) 构建目标清单
    t1, t2 = read_text(run1 / "targets-ok.txt"), read_text(run2 / "targets-ok.txt")
    if t1 is not None and t2 is not None:
        s1 = {x for x in t1.splitlines() if x.strip()}
        s2 = {x for x in t2.splitlines() if x.strip()}
        if s1 == s2:
            add("构建目标清单（%d 个目标）" % len(s1), PASS, "两次生成的目标集合完全相同")
        else:
            add("构建目标清单", FAIL,
                "run1 独有 %d 个、run2 独有 %d 个" % (len(s1 - s2), len(s2 - s1)))
    else:
        add("构建目标清单", SKIP, "缺少 targets-ok.txt")

    # 10) 产物（仅完整构建后）
    ldd1, ldd2 = read_text(run1 / "ldd.txt"), read_text(run2 / "ldd.txt")
    fl1, fl2 = read_text(run1 / "files.txt"), read_text(run2 / "files.txt")
    if ldd1 is not None and ldd2 is not None and fl1 is not None and fl2 is not None:
        ldd_ok = sorted(ldd1.splitlines()) == sorted(ldd2.splitlines())
        fl_ok = sorted(fl1.splitlines()) == sorted(fl2.splitlines())
        missing = [x for x in ldd1.splitlines() if "not found" in x]
        add("产物 ldd + 文件清单", PASS if (ldd_ok and fl_ok and not missing) else FAIL,
            "ldd 一致=%s 清单一致=%s 缺失库=%d" % (ldd_ok, fl_ok, len(missing)))
    else:
        add("产物 ldd + 文件清单", SKIP, "本阶段未做完整构建（ldd/二进制清单留到复赛）")

    return checks


def info_lines(run1: Path, run2: Path) -> list[str]:
    lines = []
    for name in ("deps-diff.json", "configure-ok.log", "configure-cov.log"):
        h1, h2 = sha256(run1 / name), sha256(run2 / name)
        if h1 and h2:
            same = "相同" if h1 == h2 else "不同"
            lines.append("%s: run1=%s run2=%s → **%s**" % (name, h1[:16], h2[:16], same))
    for key in ("configure-ok.elapsed", "configure-cov.elapsed"):
        a = (read_text(run1 / key) or "").strip()
        b = (read_text(run2 / key) or "").strip()
        if a and b:
            lines.append("%s: run1=%ss run2=%ss" % (key.replace(".elapsed", ""), a, b))
    return lines


def render_markdown(checks: list[dict], infos: list[str], run1: Path, run2: Path) -> str:
    counts = {v: sum(1 for c in checks if c["verdict"] == v) for v in (PASS, FAIL, SKIP)}
    verdict = "语义一致" if counts[FAIL] == 0 else "不一致"
    out = [
        "# G3 两次运行语义一致性比对",
        "",
        "- 运行 1：`%s`" % run1,
        "- 运行 2：`%s`" % run2,
        "- 结论：**%s**（PASS %d / FAIL %d / SKIP %d）" % (verdict, counts[PASS], counts[FAIL], counts[SKIP]),
        "",
        "| # | 检查项 | 结果 | 说明 |",
        "|---|---|---|---|",
    ]
    for i, c in enumerate(checks, 1):
        detail = str(c["detail"]).replace("|", "\\|")
        out.append("| %d | %s | %s | %s |" % (i, c["item"], c["verdict"], detail))
    if infos:
        out += ["", "## 附：原始文件哈希与耗时（仅记录，不作达标条件）", ""]
        out += ["- " + line for line in infos]
        out += ["",
                "> 哈希不同属正常：构建路径与时间戳会变。达标条件是上表的语义字段一致（ADR-0006）。"]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G3 两次运行语义一致性比对")
    parser.add_argument("--run1", required=True)
    parser.add_argument("--run2", required=True)
    parser.add_argument("--out", help="输出目录（写 compare.md / compare.json）")
    args = parser.parse_args(argv)

    run1, run2 = Path(args.run1).expanduser(), Path(args.run2).expanduser()
    checks = build_checks(run1, run2)
    infos = info_lines(run1, run2)

    markdown = render_markdown(checks, infos, run1, run2)
    print(markdown)

    counts = {v: sum(1 for c in checks if c["verdict"] == v) for v in (PASS, FAIL, SKIP)}
    payload = {
        "run1": str(run1),
        "run2": str(run2),
        "verdict": "consistent" if counts[FAIL] == 0 else "inconsistent",
        "counts": counts,
        "checks": checks,
        "hashes": infos,
    }
    if args.out:
        out_dir = Path(args.out).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "compare.md").write_text(markdown, encoding="utf-8")
        (out_dir / "compare.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已写入: %s" % (out_dir / "compare.md"))

    if counts[FAIL]:
        print("\n结论: 存在 %d 项不一致，先看 diff 再决定是否重跑。" % counts[FAIL], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
