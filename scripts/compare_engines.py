#!/usr/bin/env python3
"""对比 legacy 与 next 两次 adapt 的产物，判断行为是否一致。

用法：
    python scripts/compare_engines.py --legacy <dir> --next <dir>

退出码：0 一致；1 有差异；2 输入不合法。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

IGNORED_KEYS = {
    "out",
    "started_at",
    "finished_at",
    "updated_at",
    "duration_s",
    "ts",
    "executed_at",
    "generated_at",
    "log",
    "tail",
    "engine",
    "disk",
}
JSON_FILES = ("state.json", "plan.json", "verify.json", "software-profile.json", "repo-profile.json")


def normalize_root(value, root: Path):
    """把各自输出目录替换成 <OUT>，消除路径差异。

    证据里记录的是 Linux 绝对路径（正斜杠），而对比可能在 Windows 上跑，
    `str(Path("/a/b"))` 会变成反斜杠，所以两种写法都要替换。
    """
    variants = {str(root), root.as_posix()}
    if isinstance(value, dict):
        return {key: normalize_root(item, root) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_root(item, root) for item in value]
    if isinstance(value, str):
        for text in variants:
            value = value.replace(text, "<OUT>")
        return value.replace("\\", "/")
    return value


def normalize(value):
    if isinstance(value, dict):
        return {
            key: normalize(item)
            for key, item in value.items()
            if key not in IGNORED_KEYS
        }
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def diff_paths(left, right, prefix="") -> list[str]:
    if type(left) is not type(right):
        return ["%s: 类型不同 %s != %s" % (prefix or "<root>", type(left), type(right))]
    if isinstance(left, dict):
        out = []
        for key in sorted(set(left) | set(right)):
            if key not in left:
                out.append("%s.%s: 仅 next 有" % (prefix, key))
            elif key not in right:
                out.append("%s.%s: 仅 legacy 有" % (prefix, key))
            else:
                out.extend(diff_paths(left[key], right[key], "%s.%s" % (prefix, key)))
        return out
    if isinstance(left, list):
        if len(left) != len(right):
            return ["%s: 长度 %d != %d" % (prefix, len(left), len(right))]
        out = []
        for idx, (a, b) in enumerate(zip(left, right)):
            out.extend(diff_paths(a, b, "%s[%d]" % (prefix, idx)))
        return out
    return [] if left == right else ["%s: %r != %r" % (prefix, left, right)]


def _strip_build_noise(name: str, data):
    """产物哈希/大小/路径天然不稳定，不参与行为对比。"""
    if name == "state.json" and isinstance(data, dict):
        deb = data.get("deb")
        if isinstance(deb, dict):
            for key in ("sha256", "size", "path"):
                deb.pop(key, None)
    return data


REQUIRED_FULL = ("state.json", "plan.json", "verify.json", "software-profile.json", "report.md")
REQUIRED_DRY = ("state.json", "plan.json", "report.md")


def check_complete(root: Path, mode: str = "full") -> list[str]:
    """拒绝对失败/半成品目录做“一致”结论。"""
    required = REQUIRED_FULL if mode == "full" else REQUIRED_DRY
    missing = [name for name in required if not (root / name).exists()]
    if missing:
        return ["%s 缺少 %s" % (root, "、".join(missing))]
    state = load_json(root / "state.json")
    if not isinstance(state, dict):
        return ["%s 的 state.json 不可读" % root]
    if state.get("status") != "ok":
        return [
            "%s 不是成功运行（status=%s, failed_phase=%s）"
            % (root, state.get("status"), state.get("failed_phase", ""))
        ]
    return []


def compare_json(
    legacy: Path,
    nxt: Path,
    legacy_root: Path | None = None,
    next_root: Path | None = None,
) -> list[str]:
    """legacy_root/next_root 用于离线回放：证据里记录的是 VM 绝对路径，
    本地对比时应传入当时的输出目录，否则路径差异会淹没真实差异。
    """
    problems = []
    for name in JSON_FILES:
        left = load_json(legacy / name)
        right = load_json(nxt / name)
        if left is None and right is None:
            continue
        if left is None or right is None:
            problems.append("%s: 缺失（legacy=%s, next=%s）" % (name, left is not None, right is not None))
            continue
        left = normalize_root(_strip_build_noise(name, left), legacy_root or legacy)
        right = normalize_root(_strip_build_noise(name, right), next_root or nxt)
        diffs = diff_paths(normalize(left), normalize(right), name)
        problems.extend(diffs[:10])
    return problems


def compare_decisions(legacy: Path, nxt: Path) -> list[str]:
    def load(path: Path):
        rows: list[dict] = []
        if not path.exists():
            return rows
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return rows

    def key(row):
        return (row.get("action"), row.get("target"), row.get("result"))

    left = [key(r) for r in load(legacy / "decision-log.jsonl")]
    right = [key(r) for r in load(nxt / "decision-log.jsonl")]
    if left == right:
        return []
    return ["decision-log: %d != %d 条，或动作序列不同" % (len(left), len(right))]


def compare_report(legacy: Path, nxt: Path) -> list[str]:
    def read(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            return ""

    left = read(legacy / "report.md")
    right = read(nxt / "report.md")
    if not left or not right:
        return ["report.md: 缺失"]
    problems = []
    lh = re.findall(r"(?m)^## .+$", left)
    rh = re.findall(r"(?m)^## .+$", right)
    if len(lh) != len(rh):
        problems.append("report.md: 章节数 %d != %d" % (len(lh), len(rh)))
    # 只比"结构性/身份性"内容；耗时、大小、安装路径天然波动，不进对比。
    for label, token in (("软件", "软件"), ("画像", "画像完整度"), ("证据索引", "证据索引")):
        if (token in left) != (token in right):
            problems.append("report.md: 缺少「%s」段落（legacy=%s, next=%s）" % (label, token in left, token in right))
    for field in ("软件", "版本"):
        pattern = r"(?m)^\|\s*%s\s*\|\s*([^|]+?)\s*\|$" % field
        lv = re.search(pattern, left)
        rv = re.search(pattern, right)
        if bool(lv) != bool(rv) or (lv and rv and lv.group(1) != rv.group(1)):
            problems.append(
                "report.md: %s 不一致（%s != %s）"
                % (field, lv.group(1) if lv else "缺失", rv.group(1) if rv else "缺失")
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="对比 legacy/next 产物")
    parser.add_argument("--legacy", required=True)
    parser.add_argument("--next", required=True)
    parser.add_argument("--mode", choices=["full", "dry"], default="full")
    parser.add_argument(
        "--legacy-root",
        help="legacy 运行时的输出目录（离线回放用；默认取 --legacy 的值）",
    )
    parser.add_argument(
        "--next-root",
        help="next 运行时的输出目录（离线回放用；默认取 --next 的值）",
    )
    args = parser.parse_args(argv)

    legacy = Path(args.legacy)
    nxt = Path(args.next)
    if not legacy.is_dir() or not nxt.is_dir():
        print("输入目录不存在")
        return 2

    incomplete = check_complete(legacy, args.mode) + check_complete(nxt, args.mode)
    if incomplete:
        print("输入不完整，拒绝比较：")
        for item in incomplete:
            print("  - " + item)
        return 2

    problems = (
        compare_json(
            legacy,
            nxt,
            legacy_root=Path(args.legacy_root) if args.legacy_root else None,
            next_root=Path(args.next_root) if args.next_root else None,
        )
        + compare_decisions(legacy, nxt)
        + compare_report(legacy, nxt)
    )
    if problems:
        print("发现 %d 处差异：" % len(problems))
        for item in problems:
            print("  - " + item)
        return 1
    print("一致：state/plan/verify/profile/report/decision-log 无差异")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
