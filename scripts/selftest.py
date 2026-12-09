#!/usr/bin/env python3
"""对比两次独立 adapt 运行，生成 selftest.json / selftest.md。

用法：
    python scripts/selftest.py --a <run-a> --b <run-b> --out <dir>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

IGNORED_DECISION_KEYS = {"ts", "executed_at", "seq"}
PLAN_FIELDS = [
    "feature_mode",
    "generator",
    "build_type",
    "cmake_args",
    "install_packages",
    "enabled_features",
    "disabled_features",
]
PROFILE_IDENTITY = ["name", "id", "version", "vendor", "license", "homepage", "categories"]
DEB_FIELDS = ["Package", "Version", "Architecture", "Depends", "Installed-Size"]


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def _normalize_decisions(rows: list[dict]) -> list[dict]:
    normalized = []
    for row in rows:
        item = {k: v for k, v in row.items() if k not in IGNORED_DECISION_KEYS}
        normalized.append(item)
    normalized.sort(key=lambda d: (d.get("phase", ""), d.get("action", ""), d.get("target", "")))
    return normalized


def _normalize_plan(plan: dict) -> dict:
    out = {key: plan.get(key) for key in PLAN_FIELDS}
    for key in ("cmake_args", "install_packages", "enabled_features"):
        out[key] = sorted(out.get(key) or [])
    out["disabled_features"] = sorted(
        (out.get("disabled_features") or []),
        key=lambda d: d.get("option", "") if isinstance(d, dict) else str(d),
    )
    return out


def _normalize_artifacts(artifacts: dict) -> dict:
    items = artifacts.get("items") or []
    listing = sorted(
        (item.get("path", ""), item.get("kind", ""))
        for item in items
        if isinstance(item, dict)
    )
    counts = artifacts.get("summary", {}).get("counts", {})
    return {"items": listing, "counts": counts}


def _basename(value: str) -> str:
    text = str(value or "").replace("\\", "/").rstrip("/")
    return text.rsplit("/", 1)[-1] if "/" in text else text


def _normalize_profile(profile: dict) -> dict:
    identity = profile.get("identity") or {}
    desktop = profile.get("desktop") or {}
    complete = profile.get("completeness") or {}
    ui = profile.get("ui") or {}
    runtime = profile.get("runtime") or {}
    return {
        "identity": {key: identity.get(key, "") for key in PROFILE_IDENTITY},
        "desktop": {
            "file": _basename(desktop.get("file", "")),
            "exec": (desktop.get("entry") or {}).get("Exec", ""),
            "icon": (desktop.get("entry") or {}).get("Icon", ""),
            "categories": (desktop.get("entry") or {}).get("Categories", ""),
        },
        "completeness": {
            "passed": complete.get("passed", 0),
            "total": complete.get("total", 0),
            "missing": sorted(
                item.get("name", "") for item in (complete.get("items") or []) if not item.get("ok")
            ),
        },
        "ui": {
            "files_scanned": ui.get("files_scanned", 0),
            "windows": len(ui.get("windows") or []),
            "actions": len(ui.get("actions") or []),
        },
        "runtime": {
            "libraries": sorted(
                (lib.get("library", "") if isinstance(lib, dict) else str(lib))
                for lib in (runtime.get("libraries") or [])
            ),
            "missing": sorted(runtime.get("missing") or []),
        },
    }


def _normalize_verify(verify: dict) -> dict:
    return {
        "install_ok": verify.get("install_ok"),
        "version_output": verify.get("version_output", ""),
        "ldd_missing": sorted(verify.get("ldd_missing") or []),
        "desktop_ok": verify.get("desktop_ok"),
        "deb_readable": verify.get("deb_readable"),
    }


def _load_run(path: Path) -> dict:
    return {
        "state": _load_json(path / "state.json", {}),
        "plan": _load_json(path / "plan.json", {}),
        "artifacts": _load_json(path / "artifacts.json", {}),
        "profile": _load_json(path / "software-profile.json", {}),
        "verify": _load_json(path / "verify.json", {}),
        "decisions": _load_jsonl(path / "decision-log.jsonl"),
        "report_chapters": sum(
            1 for line in (path / "report.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("## ")
        ) if (path / "report.md").exists() else 0,
    }


def compare(a: str | Path, b: str | Path) -> dict:
    a_path, b_path = Path(a), Path(b)
    exists = {
        "a": (a_path / "state.json").is_file(),
        "b": (b_path / "state.json").is_file(),
    }
    if not (exists["a"] and exists["b"]):
        missing = [str(path) for path, ok in ((a_path, exists["a"]), (b_path, exists["b"])) if not ok]
        message = "run 目录缺少 state.json：%s" % "，".join(missing)
        check = {
            "check": "run.exists",
            "a": exists["a"],
            "b": exists["b"],
            "ok": False,
            "severity": "FAIL",
        }
        return {
            "schema_version": 1,
            "a": str(a_path),
            "b": str(b_path),
            "ok": False,
            "error": message,
            "failures": [check],
            "warnings": [],
            "checks": [check],
        }

    run_a = _load_run(a_path)
    run_b = _load_run(b_path)
    checks: list[dict] = []

    def add(name: str, left, right, severity: str = "FAIL"):
        ok = left == right
        checks.append(
            {
                "check": name,
                "a": left,
                "b": right,
                "ok": ok,
                "severity": "OK" if ok else severity,
            }
        )

    add("state.status", run_a["state"].get("status"), run_b["state"].get("status"))
    add("source_sha256", run_a["state"].get("source_sha256"), run_b["state"].get("source_sha256"))
    add("plan", _normalize_plan(run_a["plan"]), _normalize_plan(run_b["plan"]))
    add("decisions", _normalize_decisions(run_a["decisions"]), _normalize_decisions(run_b["decisions"]))
    add("artifacts", _normalize_artifacts(run_a["artifacts"]), _normalize_artifacts(run_b["artifacts"]))
    add("profile", _normalize_profile(run_a["profile"]), _normalize_profile(run_b["profile"]))
    add("verify", _normalize_verify(run_a["verify"]), _normalize_verify(run_b["verify"]))
    add("report.chapters", run_a["report_chapters"], run_b["report_chapters"])

    deb_a = (run_a["verify"].get("deb_fields") or {})
    deb_b = (run_b["verify"].get("deb_fields") or {})
    add(
        "deb.fields",
        {key: deb_a.get(key, "") for key in DEB_FIELDS},
        {key: deb_b.get(key, "") for key in DEB_FIELDS},
    )

    size_a = (run_a["state"].get("deb") or {}).get("size", 0)
    size_b = (run_b["state"].get("deb") or {}).get("size", 0)
    if size_a and size_b:
        ratio = abs(size_a - size_b) / max(size_a, size_b)
        checks.append(
            {
                "check": "deb.size",
                "a": size_a,
                "b": size_b,
                "ok": ratio <= 0.05,
                "severity": "OK" if ratio <= 0.05 else "WARN",
            }
        )

    duration_a = (run_a["state"].get("phases") or {}).get("build", {}).get("duration_s", 0)
    duration_b = (run_b["state"].get("phases") or {}).get("build", {}).get("duration_s", 0)
    if duration_a and duration_b:
        ratio = abs(duration_a - duration_b) / max(duration_a, duration_b)
        checks.append(
            {
                "check": "build.duration",
                "a": duration_a,
                "b": duration_b,
                "ok": ratio <= 0.20,
                "severity": "OK" if ratio <= 0.20 else "WARN",
            }
        )

    failures = [c for c in checks if c["severity"] == "FAIL"]
    warnings = [c for c in checks if c["severity"] == "WARN"]
    return {
        "schema_version": 1,
        "a": str(a),
        "b": str(b),
        "ok": not failures,
        "failures": failures,
        "warnings": warnings,
        "checks": checks,
    }


def render_markdown(result: dict) -> str:
    lines = ["# 两次运行一致性自测\n"]
    lines.append("> 对比 A/B 两次独立运行；时间戳、耗时、临时路径不参与一致性判断。\n")
    lines.append(
        "结论：**%s**\n" % ("通过" if result["ok"] else "未通过")
    )
    if result.get("error"):
        lines.append("> 无法比较：%s\n" % result["error"])
    lines.append("| 检查 | A | B | 结果 |")
    lines.append("|---|---|---|---|")
    for check in result["checks"]:
        lines.append(
            "| %s | %s | %s | %s |"
            % (
                check["check"],
                _cell(check["a"]),
                _cell(check["b"]),
                check["severity"],
            )
        )
    if result["failures"]:
        lines.append("\n## 阻断项\n")
        for item in result["failures"]:
            lines.append("- `%s`：A=%s，B=%s" % (item["check"], _cell(item["a"]), _cell(item["b"])))
    if result["warnings"]:
        lines.append("\n## 警告项\n")
        for item in result["warnings"]:
            lines.append("- `%s`：A=%s，B=%s" % (item["check"], _cell(item["a"]), _cell(item["b"])))
    lines.append("\n## 环境与输入\n")
    lines.append("- A：`%s`" % result["a"])
    lines.append("- B：`%s`" % result["b"])
    return "\n".join(lines) + "\n"


def _cell(value) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True) if not isinstance(value, str) else value
    if len(text) > 160:
        text = text[:157] + "..."
    return text.replace("|", "\\|").replace("\n", " ")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="对比两次 adapt 运行")
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    result = compare(args.a, args.b)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "selftest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "selftest.md").write_text(render_markdown(result), encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "failures": len(result["failures"]), "warnings": len(result["warnings"]), "error": result.get("error", "")}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
