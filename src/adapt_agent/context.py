"""Tier-1 上下文包：只给模型"判断所需"，不给源码和原始日志。

设计约束：
- 所有字段可追溯到 diff / profile / 错误行号；
- 预览 ≤ 1200 字符；
- 绝对路径、URL、key、邮箱、IP 在发送前替换；
- 不把整份日志或源码拼进 prompt。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

MAX_EXCERPT_CHARS = 1200
MAX_EXCERPT_LINES = 10

URL_RE = re.compile(r"https?://[^\s\"']+", re.I)
WIN_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"']+")
POSIX_PATH_RE = re.compile(r"(?:/[\w.@+-]+){2,}/?")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
TOKEN_RE = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")

ERROR_RE = re.compile(
    r"(?i)(fatal error|cmake error|could not find|could NOT find|"
    r"undefined reference|no such file|not found|permission denied|"
    r"cannot find|missing:|gcovr|no package .* found|error:)"
)


def _basename(value: str) -> str:
    value = value.rstrip("/\\")
    if "\\" in value:
        return value.rsplit("\\", 1)[-1]
    return value.rsplit("/", 1)[-1]


def redact(text: str, max_chars: int = MAX_EXCERPT_CHARS) -> tuple[str, dict[str, int]]:
    """把文本压成 Tier-1 片段，并返回各规则命中次数。"""
    counts = {"absolute_path": 0, "url": 0, "token": 0, "email": 0, "ipv4": 0}
    if not text:
        return "", counts

    def _url(_match):
        counts["url"] += 1
        return "<url>"

    def _win(_match):
        counts["absolute_path"] += 1
        return _basename(_match.group(0))

    def _posix(_match):
        counts["absolute_path"] += 1
        return _basename(_match.group(0))

    def _email(_match):
        counts["email"] += 1
        return "<email>"

    def _ip(_match):
        counts["ipv4"] += 1
        return "<ip>"

    def _token(_match):
        counts["token"] += 1
        return "<redacted-token>"

    clean = URL_RE.sub(_url, text)
    clean = WIN_PATH_RE.sub(_win, clean)
    clean = POSIX_PATH_RE.sub(_posix, clean)
    clean = EMAIL_RE.sub(_email, clean)
    clean = IPV4_RE.sub(_ip, clean)
    clean = TOKEN_RE.sub(_token, clean)
    clean = clean.strip()
    if len(clean) > max_chars:
        head = max_chars // 2
        tail = max_chars - head
        clean = clean[:head] + "\n…<truncated>…\n" + clean[-tail:]
    return clean, counts


def _line_text(raw: str) -> str:
    text = raw.strip()
    # runner 日志头尾是 "# cmd: ..." 之类的元信息，直接跳过
    if text.startswith("# "):
        return ""
    return text


def extract_error_excerpt(
    text: str, max_lines: int = MAX_EXCERPT_LINES
) -> tuple[list[dict], int | None]:
    """从日志尾部取首错附近的行；没有任何错误特征时取最后 max_lines 行。

    返回 [(line_no, text), ...] 和首错行号（1 基）。
    """
    lines = (text or "").splitlines()
    first: int | None = None
    for idx, line in enumerate(lines):
        if ERROR_RE.search(line):
            first = idx
            break
    if first is None:
        start = max(0, len(lines) - max_lines)
        first = start
    else:
        start = max(0, first - max_lines // 2)
    end = min(len(lines), start + max_lines)
    excerpt: list[dict] = []
    for idx in range(start, end):
        text_line = _line_text(lines[idx])
        if not text_line:
            continue
        clean, _ = redact(text_line, max_chars=240)
        excerpt.append({"line": idx + 1, "text": clean})
    return excerpt, (first + 1 if lines else None)


def _dep_names(profile) -> tuple[list[str], list[str]]:
    required: list[str] = []
    optional: list[str] = []
    for dep in getattr(profile, "find_packages", []):
        if getattr(dep, "required", True):
            required.append(dep.name)
        else:
            optional.append(dep.name)
    return sorted(set(required)), sorted(set(optional))


def build_plan_context(profile, diff_result, rule_plan) -> dict:
    required, optional = _dep_names(profile)
    missing = sorted(
        {
            item.name
            for item in getattr(diff_result, "items", [])
            if getattr(item, "status", "") == "missing"
        }
    )
    unknown = sorted(
        {
            item.name
            for item in getattr(diff_result, "items", [])
            if getattr(item, "status", "") == "unknown"
        }
    )
    versions = {}
    for item in getattr(diff_result, "items", []):
        for name, version in (getattr(item, "installed", {}) or {}).items():
            versions[name] = version
    options = [opt.get("name", "") for opt in getattr(profile, "cmake_options", [])]
    return {
        "task": {"phase": "plan", "feature_mode": getattr(rule_plan, "feature_mode", "auto")},
        "project": {
            "build_system": getattr(profile, "build_system", ""),
            "required": required,
            "optional": optional,
            "options": sorted({o for o in options if o}),
        },
        "env": {"missing": missing, "unknown": unknown, "installed_versions": versions},
        "rule_plan": {
            "cmake_args": list(getattr(rule_plan, "cmake_args", [])),
            "install_packages": list(getattr(rule_plan, "install_packages", [])),
            "disabled_features": list(getattr(rule_plan, "disabled_features", [])),
            "confidence": getattr(rule_plan, "confidence", 0.0),
        },
        "constraints": [
            "不得关闭必需特性",
            "包名只能来自依赖知识库",
            "只输出 JSON",
        ],
    }


def build_diagnosis_context(
    phase: str,
    error_text: str,
    options: list[str],
    attempts: list[dict] | None = None,
    missing_packages: list[str] | None = None,
    target_count: int = 0,
) -> dict:
    excerpt, first_line = extract_error_excerpt(error_text)
    return {
        "task": {"phase": "diagnose", "goal": "判断错误类别并给出一个动作"},
        "error": {
            "phase": phase,
            "first_error_line": first_line,
            "excerpt": excerpt,
            "excerpt_chars": sum(len(i["text"]) for i in excerpt),
        },
        "project": {
            "cmake_options": sorted({o for o in options if o}),
            "target_count": target_count,
        },
        "env": {"missing_packages": sorted(set(missing_packages or []))},
        "history": [
            {
                "action": a.get("action", ""),
                "target": a.get("target", ""),
                "result": a.get("result", ""),
            }
            for a in (attempts or [])[-5:]
        ],
        "constraints": [
            "evidence 必须引用输入片段",
            "只能给一个动作",
            "包名必须来自依赖知识库",
            "证据不足输出 escalate",
        ],
    }


def context_preview(context: dict, max_chars: int = MAX_EXCERPT_CHARS) -> tuple[str, dict[str, int]]:
    """把上下文包序列化成脱敏预览，返回文本和脱敏统计。"""
    import json

    text = json.dumps(context, ensure_ascii=False, separators=(",", ":"))
    return redact(text, max_chars=max_chars)


def request_fields(context: dict) -> list[str]:
    """列出本次发送的顶层字段，写进审计。"""
    fields: list[str] = []
    for key, value in context.items():
        if isinstance(value, dict):
            fields.extend("%s.%s" % (key, sub) for sub in value)
        else:
            fields.append(key)
    return sorted(fields)


def safe_basename(path: str | Path) -> str:
    return os.path.basename(str(path).replace("\\", "/"))
