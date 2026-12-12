"""决策五元组的唯一读写入口。

每个有副作用的动作（装包、建 swap、修复、安装冒烟、回退）都要在这里落一条：
动作 / 证据 / 理由 / 预期 / 结果。bootstrap 和 adapt 共用同一套格式，
adapt 在分析阶段把 bootstrap 的记录接过来，最终 `decision-log.jsonl` 按发生顺序完整可查。
"""

from __future__ import annotations

import json
from pathlib import Path

from .timeutil import now_iso

FIVE_FIELDS = ("action", "evidence", "rationale", "expected", "result")


def load_rows(path: str | Path) -> list[dict]:
    target = Path(path)
    if not target.is_file():
        return []
    rows: list[dict] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            rows.append(item)
    return rows


def dump_rows(rows: list[dict], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return target


def merge_rows(old: list[dict], new: list[dict]) -> list[dict]:
    """按 (action, target) 去重，保留先发生的那条（它已经回填了结果）。"""
    merged: list[dict] = []
    seen: set[tuple] = set()
    for row in list(old) + list(new):
        key = (row.get("action"), row.get("target"))
        if key in seen:
            continue
        seen.add(key)
        merged.append(row)
    for idx, row in enumerate(merged, 1):
        row["seq"] = idx
    return merged


class DecisionLog:
    def __init__(self, out: str | Path) -> None:
        self.path = Path(out) / "decision-log.jsonl"
        self.rows = load_rows(self.path)

    def add(
        self,
        action: str,
        target: str,
        rationale: str,
        expected: str,
        result: str = "pending",
        phase: str = "repair",
        evidence: str = "",
    ) -> dict:
        row = {
            "seq": len(self.rows) + 1,
            "ts": now_iso(),
            "phase": phase,
            "action": action,
            "target": target,
            "evidence": evidence,
            "rationale": rationale,
            "expected": expected,
            "result": result,
        }
        self.rows.append(row)
        self.save()
        return row

    def save(self) -> None:
        dump_rows(self.rows, self.path)

    def replace(self, rows: list[dict]) -> None:
        self.rows = list(rows)
        self.save()

    def merge(self, rows: list[dict]) -> None:
        self.replace(merge_rows(self.rows, rows))

    def backfill_installed(self, installed: set[str]) -> None:
        changed = False
        for row in self.rows:
            if (
                row.get("action") == "install_package"
                and row.get("result") == "pending"
                and row.get("target") in installed
            ):
                row["result"] = "ok"
                row["executed_at"] = now_iso()
                changed = True
        if changed:
            self.save()

    def backfill(self, installed: set[str], ok: bool) -> None:
        for row in self.rows:
            if row.get("action") == "install_package" and row.get("target") in installed:
                row["result"] = "ok" if ok else "fail"
                row["executed_at"] = now_iso()
        self.save()

    def finalize(self, installed: set[str]) -> None:
        """报告前收口：不允许残留 pending。"""
        changed = False
        for row in self.rows:
            if row.get("result") != "pending":
                continue
            action = row.get("action")
            target = row.get("target", "")
            if action == "install_package" and target in installed:
                row["result"] = "ok"
            elif action == "escalate":
                row["result"] = "escalated"
            else:
                row["result"] = "skipped"
            row["executed_at"] = now_iso()
            changed = True
        if changed:
            self.save()
