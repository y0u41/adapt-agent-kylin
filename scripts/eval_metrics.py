#!/usr/bin/env python3
"""从运行目录计算“决策质量”指标。

口径（写死在这里，报告与答辩引用同一口径）：

- 决策总数：`decision-log.jsonl` 的有效行数；
- 决策回填率：`result` 不为空且不为 `pending` 的比例；
- 证据完整率：五元组 `action/evidence/rationale/expected/result` 均非空的比例；
- 修复动作数：`action` 属于 Install/SetOption/Disable/Rebuild/LowerJobs 的条数
  （bootstrap 阶段的环境预置不算修复动作）；
- 升级数：`action=escalate` 或 `result=escalated` 的条数；
- 一次通过率：构建阶段 `attempts <= 1` 且状态为 ok 的轮次比例；
- 模型调用：`audit/llm-calls.jsonl` 的行数、回退次数、非 ok 次数；
- 拒绝率：模型输出被 schema/白名单拒绝的次数 / 模型调用次数（无调用记 0）。

用法：
    python scripts/eval_metrics.py --out docs/runs/eval-metrics \
        docs/runs/2026-12-08-m2/b-minizip-diagnose docs/runs/2026-12-09-clean-ab/a
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

FIVE = ("action", "evidence", "rationale", "expected", "result")
REPAIR_ACTIONS = {
    "install_package",
    "set_cmake_option",
    "disable_optional_feature",
    "rebuild_clean",
    "lower_parallelism",
}


def _jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            rows.append(item)
    return rows


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _rejections(state: dict) -> int:
    count = 0
    llm = state.get("llm") or {}
    errors = llm.get("validation_errors") or []
    count += len(errors) if isinstance(errors, list) else 0
    for item in state.get("diagnosis") or []:
        if isinstance(item, dict):
            count += len(item.get("problems") or [])
    return count


def analyze(run_dir: Path) -> dict:
    decisions = _jsonl(run_dir / "decision-log.jsonl")
    total = len(decisions)
    backfilled = sum(1 for row in decisions if str(row.get("result", "")).strip() not in {"", "pending"})
    complete = sum(1 for row in decisions if all(str(row.get(key, "")).strip() for key in FIVE))
    repairs = sum(
        1
        for row in decisions
        if row.get("action") in REPAIR_ACTIONS and (row.get("phase") or "") != "bootstrap"
    )
    escalations = sum(
        1 for row in decisions if row.get("action") == "escalate" or row.get("result") == "escalated"
    )

    state = _json(run_dir / "state.json", {})
    build = ((state.get("phases") or {}).get("build") or {})
    attempts = build.get("attempts")
    first_pass = bool(build.get("status") == "ok" and isinstance(attempts, int) and attempts <= 1)

    calls = _jsonl(run_dir / "audit" / "llm-calls.jsonl")
    fallbacks = sum(1 for row in calls if row.get("fallback"))
    not_ok = sum(1 for row in calls if row.get("status") not in (None, "ok"))
    rejected = _rejections(state)

    return {
        "run": str(run_dir),
        "status": state.get("status", ""),
        "build_status": build.get("status", ""),
        "decisions": total,
        "backfilled": backfilled,
        "complete": complete,
        "repairs": repairs,
        "escalations": escalations,
        "build_attempts": attempts,
        "first_pass": first_pass,
        "llm_calls": len(calls),
        "llm_fallbacks": fallbacks,
        "llm_not_ok": not_ok,
        "rejected": rejected,
    }


def _rate(part: float, whole: float) -> float:
    return round(part / whole, 4) if whole else 0.0


def summarize(rows: list[dict]) -> dict:
    decisions = sum(row["decisions"] for row in rows)
    calls = sum(row["llm_calls"] for row in rows)
    built = [row for row in rows if row.get("build_status")]
    return {
        "runs": len(rows),
        "runs_with_build": len(built),
        "decisions": decisions,
        "backfill_rate": _rate(sum(row["backfilled"] for row in rows), decisions),
        "evidence_rate": _rate(sum(row["complete"] for row in rows), decisions),
        "repairs": sum(row["repairs"] for row in rows),
        "escalations": sum(row["escalations"] for row in rows),
        "first_pass_rate": _rate(sum(1 for row in built if row["first_pass"]), len(built)),
        "llm_calls": calls,
        "llm_fallbacks": sum(row["llm_fallbacks"] for row in rows),
        "rejection_rate": _rate(sum(row["rejected"] for row in rows), calls),
    }


def render_markdown(rows: list[dict], summary: dict) -> str:
    lines = ["# 决策质量指标\n", "> 由 `scripts/eval_metrics.py` 从运行目录计算，口径见脚本 docstring。\n"]
    lines.append("| 运行 | 决策 | 回填 | 证据完整 | 修复 | 升级 | 构建尝试 | 一次通过 | 调用 | 回退 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for row in rows:
        name = Path(row["run"]).name
        suffix = "（%s）" % Path(row["run"]).parent.name if Path(row["run"]).parent.name else ""
        lines.append(
            "| %s%s | %d | %d | %d | %d | %d | %s | %s | %d | %d |"
            % (
                name,
                suffix,
                row["decisions"],
                row["backfilled"],
                row["complete"],
                row["repairs"],
                row["escalations"],
                "" if row["build_attempts"] is None else row["build_attempts"],
                "是" if row["first_pass"] else "否",
                row["llm_calls"],
                row["llm_fallbacks"],
            )
        )
    lines.append("")
    lines.append("汇总：")
    lines.append("")
    lines.append("```text")
    lines.append("决策数        %d" % summary["decisions"])
    if summary["decisions"]:
        lines.append("决策回填率    %.1f%%" % (summary["backfill_rate"] * 100))
        lines.append("证据完整率    %.1f%%" % (summary["evidence_rate"] * 100))
    else:
        # 没有修复动作 ≠ 质量差；分母为 0 时显示 N/A，避免误读成 0%。
        lines.append("决策回填率    N/A（本组无决策）")
        lines.append("证据完整率    N/A（本组无决策）")
    lines.append("一次通过率    %.1f%%" % (summary["first_pass_rate"] * 100))
    lines.append("模型调用      %d 次，回退 %d 次" % (summary["llm_calls"], summary["llm_fallbacks"]))
    if summary["llm_calls"]:
        lines.append("拒绝率        %.1f%%" % (summary["rejection_rate"] * 100))
    else:
        lines.append("拒绝率        N/A（未调用模型）")
    lines.append("```")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="计算决策质量指标")
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--out", help="输出前缀，生成 <out>.json 与 <out>.md")
    args = parser.parse_args(argv)

    rows = [analyze(Path(item)) for item in args.runs]
    summary = summarize(rows)
    result = {"schema_version": 1, "summary": summary, "runs": rows}

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        out.with_suffix(".md").write_text(render_markdown(rows, summary), encoding="utf-8")
        print(out.with_suffix(".md"))
    else:
        print(render_markdown(rows, summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
