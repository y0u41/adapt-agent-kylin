#!/usr/bin/env python3
"""打印一次 adapt 运行的关键验收字段（供场景脚本调用）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def summarize(out: str | Path) -> dict:
    out = Path(out)
    state = _load(out / "state.json", {})
    verify = _load(out / "verify.json", {})
    profile = _load(out / "software-profile.json", {})
    decisions = []
    log = out / "decision-log.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    decisions.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    audit = []
    audit_path = out / "audit" / "llm-calls.jsonl"
    if audit_path.exists():
        for line in audit_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                audit.append(json.loads(line))
    diagnoses = state.get("diagnosis") or []
    completeness = profile.get("completeness") or {}
    return {
        "out": str(out),
        "status": state.get("status", ""),
        "failed_phase": state.get("failed_phase", ""),
        "errors": [e.get("error", "") for e in state.get("errors", [])],
        "build": (state.get("phases") or {}).get("build", {}).get("status", ""),
        "llm_calls": len(audit),
        "llm_reason": (state.get("llm") or {}).get("reason", ""),
        "llm_error": (state.get("llm") or {}).get("error", ""),
        "llm_validation_errors": (state.get("llm") or {}).get("validation_errors", []),
        "llm_statuses": sorted({r.get("status", "") for r in audit}),
        "llm_adopted": (state.get("llm") or {}).get("adopted", 0),
        "diagnoses": len(diagnoses),
        "diagnosis_statuses": [d.get("status", "") for d in diagnoses],
        "diagnosis_problems": [p for d in diagnoses for p in (d.get("problems") or [])],
        "decisions": len(decisions),
        "pending": sum(1 for d in decisions if d.get("result") == "pending"),
        "escalated": sum(1 for d in decisions if d.get("result") == "escalated"),
        "profile": "%s/%s" % (completeness.get("passed", 0), completeness.get("total", 0)),
        "install_ok": verify.get("install_ok"),
        "version": verify.get("version_output", ""),
        "ldd_missing": verify.get("ldd_missing", []),
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("用法: summarize_run.py <out>", file=sys.stderr)
        return 2
    print(json.dumps(summarize(args[0]), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
