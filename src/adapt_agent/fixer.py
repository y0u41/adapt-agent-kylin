"""Fixer：把已校验的 diagnosis action 翻译成确定性修复计划。

这里不执行命令；执行由 pipeline 负责（apt、configure、build）。
这样 Fixer 可单测，也不需要模型直接碰 shell。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .planner import BuildPlan, disable_feature, set_cmake_arg


@dataclass
class FixPlan:
    kind: str  # install | cmake | disable | jobs | clean | escalate
    packages: list[str] = field(default_factory=list)
    option: str = ""
    value: str = ""
    feature: str = ""
    jobs: int = 0
    reason: str = ""


def plan_fix(action: dict) -> FixPlan:
    kind = action.get("type", "")
    if kind == "install_package":
        return FixPlan(kind="install", packages=list(action.get("packages") or []))
    if kind == "set_cmake_option":
        return FixPlan(
            kind="cmake",
            option=str(action.get("option", "")),
            value=str(action.get("value", "")),
        )
    if kind == "disable_optional_feature":
        return FixPlan(kind="disable", feature=str(action.get("feature", "")))
    if kind == "lower_parallelism":
        try:
            jobs = int(action.get("jobs", 1))
        except (TypeError, ValueError):
            jobs = 1
        return FixPlan(kind="jobs", jobs=max(1, jobs))
    if kind == "rebuild_clean":
        return FixPlan(kind="clean")
    if kind == "escalate":
        return FixPlan(kind="escalate", reason=str(action.get("reason", "")))
    raise ValueError("未知动作: %s" % kind)


def apply_plan(plan: BuildPlan, fix: FixPlan, reason: str = "") -> None:
    if fix.kind == "cmake":
        set_cmake_arg(plan, fix.option, fix.value)
    elif fix.kind == "disable":
        disable_feature(plan, fix.feature, reason or "诊断建议关闭可选特性")
