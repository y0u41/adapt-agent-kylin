"""escalate.json：失败时把「卡在哪、证据是什么、下一步做什么」写成结构化交接。

设计原则（对应 docs/AGENTS.md 第 7 节）：
- 升级不是失败，而是带证据的交接；
- 只记录能从日志/状态里指认的事实，不猜根因；
- 下一步建议按阶段给出固定清单，避免"再试一次"这种空话。

调用方在捕获阶段异常后调用 `write_escalate`，文件落在 <out>/escalate.json。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .timeutil import now_iso as _now

SCHEMA_VERSION = 1

# 阶段 → 默认下一步建议。顺序即优先级。
# 流水线的每个阶段都必须在这里有条目；缺了交接文件就只剩"失败"而没有"下一步"。
PHASE_NEXT_STEPS: dict[str, list[str]] = {
    "preflight": [
        "确认源码目录完整、构建文件存在（CMakeLists.txt / configure / meson.build / Makefile）",
        "先跑 bootstrap，确认 ready=true 再进入 adapt",
    ],
    "analyze": [
        "确认源码目录可读、没有被构建产物污染",
        "环境探测失败时，检查 dpkg-query 与 pkg-config 是否可用",
        "可用 --env 回放一份已有的环境快照，先排除探测问题",
    ],
    "plan": [
        "查看 state.json 的 errors，确认计划生成失败的原因",
        "知识库缺少映射时补充 deps-kb.json 后重试，不要手写包名",
    ],
    "install": [
        "查看 logs/install-deps.log 尾部，区分 sudo 未配置免密、apt 源不可用、包名不存在三种情况",
        "sudo -n true 失败时先配置 NOPASSWD；依赖已预装时可加 --no-install-deps",
        "apt 源不可用时配置可用源，再重新运行 bootstrap",
    ],
    "configure": [
        "查看 logs/configure.log 尾部，确认是缺依赖、工具版本还是参数问题",
        "缺依赖时重新跑 bootstrap，让 manifest 覆盖新增头文件/库",
        "工具版本不足时升级对应工具，或改用与当前环境兼容的源码版本",
    ],
    "build": [
        "查看 logs/build.log 尾部，区分缺头文件、语法错误与资源不足（OOM）",
        "资源不足时降低并发（--jobs 1）或增加 swap",
    ],
    "install-stage": [
        "确认安装步骤支持 DESTDIR（Make 项目常见不支持的写法）",
        "查看 logs/install.log 尾部，确认安装前缀是否被写成绝对路径",
    ],
    "package": [
        "查看 logs/package.log 与 logs/package-deps.log，确认 dpkg-deb / dpkg-shlibdeps 可用",
        "文件与系统包重叠时，检查 control 的 Replaces 字段是否生成",
    ],
    "artifacts": [
        "确认 install-stage 已把文件安装到暂存目录（stage/）",
        "查看 logs/install.log，确认安装路径是否在 /usr 之下",
    ],
    "software-profile": [
        "确认 artifacts.json 已生成且非空",
        "缺少上游元数据时补充 .desktop 或 AppStream 文件；不要为了完整度猜字段",
    ],
    "verify": [
        "查看 logs/install-deb.log，确认依赖闭包与文件冲突",
        "无桌面环境的项目跳过 desktop 校验即可，不影响 .deb 结论",
    ],
    "report": ["查看 state.json 的 failed_phase 与 logs/ 目录，确认报告模板所需输入是否缺失"],
}

REASON_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tool_version", ("Meson version", "requires >=", "版本不满足", "too old")),
    ("unsupported_build_system", ("构建系统", "build system")),
    ("security_policy", ("KYSEC", "KySec")),
    ("package_conflict", ("试图覆盖", "trying to overwrite", "conflicts with")),
    ("missing_dependency", ("缺少", "not found", "No such file", "Could NOT find")),
    ("permission", ("Permission denied", "权限不够")),
)

_ERROR_LINE = re.compile(
    r"(?i)(error|fatal|失败|cannot|not found|no such file|undefined reference|permission denied)"
)


def _tail(path: Path, max_chars: int = 4000) -> str:
    if not path.is_file():
        return ""
    size = path.stat().st_size
    with path.open("rb") as fh:
        if size > max_chars:
            fh.seek(-max_chars, 2)
        return fh.read().decode("utf-8", errors="replace")


def _error_lines(text: str, limit: int = 8) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    hits = [line for line in lines if _ERROR_LINE.search(line)]
    return (hits or lines[-limit:])[:limit]


def classify_reason(phase: str, error: str, logs: list[str]) -> str:
    haystack = "\n".join([error] + logs)
    for reason, needles in REASON_KEYWORDS:
        if any(needle.lower() in haystack.lower() for needle in needles):
            return reason
    return "%s_failed" % phase.replace("-", "_")


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def build_escalate(
    out: str | Path,
    phase: str,
    error: str,
    log_names: list[str] | None = None,
    next_steps: list[str] | None = None,
) -> dict:
    out = Path(out)
    log_names = log_names or ["logs/%s.log" % phase.replace("-stage", "")]
    logs: list[dict] = []
    tails: list[str] = []
    for name in log_names:
        path = out / name
        tail = _tail(path)
        logs.append({"path": name, "exists": path.is_file(), "tail": tail[-1200:]})
        tails.append(tail)

    state = _load_json(out / "state.json")
    plan = _load_json(out / "plan.json")
    profile = _load_json(out / "software-profile.json")
    identity = profile.get("identity", {}) if isinstance(profile, dict) else {}

    error_lines = _error_lines("\n".join(tails)) or _error_lines(error)
    reason = classify_reason(phase, error, tails)
    steps = list(next_steps or PHASE_NEXT_STEPS.get(phase, []))
    if reason == "unsupported_build_system":
        steps.insert(0, "确认构建系统在支持矩阵内（CMake/Autotools/Meson/Make），否则属于范围外")
    if reason == "tool_version":
        steps.insert(0, "按日志中的版本下限升级工具，或换用兼容版本源码")

    reproduce = state.get("command") or ""
    if not reproduce:
        reproduce = (
            "bash run.sh --src %s --out %s --adapt --yes --manifest %s"
            % (
                state.get("src", "<src>"),
                out.as_posix(),
                (state.get("options", {}) or {}).get("manifest", "<manifest>"),
            )
        )

    escalate = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": _now(),
        "kind": "escalate",
        "phase": phase,
        "reason_class": reason,
        "summary": error.strip().splitlines()[0][:300] if error.strip() else "阶段失败",
        "error": error.strip()[:2000],
        "context": {
            "src": state.get("src", ""),
            "software": identity.get("name", ""),
            "version": identity.get("version", ""),
            "build_system": plan.get("build_system", ""),
            "feature_mode": (state.get("options", {}) or {}).get("feature_mode", ""),
            "jobs": (state.get("options", {}) or {}).get("jobs", ""),
        },
        "evidence": {
            "state": "state.json",
            "logs": [item for item in logs if item["exists"]],
            "first_error_lines": error_lines,
            "failed_phase": state.get("failed_phase", phase),
            "attempts": state.get("errors", [])[-5:],
        },
        "next_steps": steps,
        "reproduce": reproduce,
        "human_actions": [
            "按 next_steps 处理后，从同一 bootstrap 产物重跑 adapt",
            "若判断为工具缺陷，保留 escalate.json 与 logs/ 作为复现材料",
        ],
    }
    return escalate


def write_escalate(
    out: str | Path,
    phase: str,
    error: str,
    log_names: list[str] | None = None,
    next_steps: list[str] | None = None,
) -> Path:
    out_path = Path(out)
    out_path.mkdir(parents=True, exist_ok=True)
    escalate = build_escalate(out_path, phase, error, log_names=log_names, next_steps=next_steps)
    target = out_path / "escalate.json"
    target.write_text(
        json.dumps(escalate, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target
