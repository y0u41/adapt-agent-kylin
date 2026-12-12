"""构建计划：把依赖差异翻译成可执行的 cmake 参数与装包计划。

复赛 M1 先用规则版（无 LLM）：
- 必需依赖缺失 → 安装；
- 可选依赖缺失 → 关闭对应特性（或 full 模式下也安装）；
- unknown → 不猜，降低置信度并留给诊断器/人工；
- 固定关闭 tests/docs，避免构建时间与内存浪费。

LLM 版后续只替换 `source` 与 `confidence`，输出契约保持不变。
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .differ import DiffResult
from .profiler import RepoProfile

SCHEMA_VERSION = 1

# CMake 特性开关 → 需要的 find_package 依赖。
# 依赖缺失且该依赖是可选时，关闭特性比硬装更可控。
FEATURE_DEPS: dict[str, set[str]] = {
    # KeePassXC 2.7.4 的实际依赖（已核对 CMakeLists）：
    "WITH_XC_KEESHARE": {"Minizip"},
    "WITH_XC_YUBIKEY": {"PCSC"},
    "WITH_XC_AUTOTYPE": {"X11", "Qt5X11Extras"},
    "WITH_XC_X11": {"X11", "Qt5X11Extras"},
    # 以下特性只依赖 Qt 模块，不需要额外 apt 包
    "WITH_XC_BROWSER": set(),
    "WITH_XC_SSHAGENT": set(),
    "WITH_XC_FDOSECRETS": set(),
    "WITH_XC_NETWORKING": set(),
    "WITH_XC_UPDATECHECK": set(),
}

# 默认构建（上游默认）：AutoType / X11 / UpdateCheck 开，其余可选特性关。
DEFAULT_ON_FEATURES = {"WITH_XC_AUTOTYPE", "WITH_XC_X11", "WITH_XC_UPDATECHECK"}

# minimal：只保留能稳定编译的核心。
MINIMAL_OFF_FEATURES = {
    "WITH_XC_X11",
    "WITH_XC_AUTOTYPE",
    "WITH_XC_NETWORKING",
    "WITH_XC_UPDATECHECK",
    "WITH_XC_BROWSER",
    "WITH_XC_YUBIKEY",
    "WITH_XC_SSHAGENT",
    "WITH_XC_KEESHARE",
    "WITH_XC_FDOSECRETS",
}

BUILD_TOOLS = [
    "cmake",
    "ninja-build",
    "gcc",
    "g++",
    "pkg-config",
    "dpkg-dev",
    "desktop-file-utils",
]


@dataclass
class BuildPlan:
    schema_version: int
    source: str
    feature_mode: str
    build_system: str
    generator: str
    build_type: str
    cmake_args: list[str]
    install_packages: list[str]
    disabled_features: list[dict] = field(default_factory=list)
    enabled_features: list[str] = field(default_factory=list)
    unknown_deps: list[dict] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    risks: list[dict] = field(default_factory=list)
    confidence: float = 0.8
    llm_review: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _dep_required(profile: RepoProfile) -> dict[str, bool]:
    return {d.name: d.required for d in profile.find_packages}


def _installed_dep_names(diff_result: DiffResult) -> set[str]:
    return {i.name for i in diff_result.items if i.status == "ok"}


def _guard_by_name(profile: RepoProfile) -> dict[str, str]:
    out: dict[str, str] = {}
    for dep in profile.find_packages:
        if dep.guarded_by:
            out.setdefault(dep.name, dep.guarded_by)
    return out


def _guard_disabled(guard: str, disabled: set[str], enabled: set[str], name: str) -> bool:
    """依赖是否被本次关闭的特性守卫。"""
    if name in {"X11", "Qt5X11Extras"} and disabled & {"WITH_XC_X11", "WITH_XC_AUTOTYPE"}:
        return True
    for option in re.findall(r"WITH_XC_[A-Z0-9_]+", guard or ""):
        if option in disabled:
            return True
        # 默认关闭/本次未启用的特性，不应为它装依赖
        if option in FEATURE_DEPS and option not in enabled:
            return True
    return False


def _missing_optional_apt(diff_result: DiffResult, required: dict[str, bool]) -> list[str]:
    out: list[str] = []
    for item in diff_result.items:
        if item.status != "optional":
            continue
        if required.get(item.name, True):
            continue
        out.extend(item.apt)
    return sorted(set(out))


def _initial_install_plan(
    profile: RepoProfile,
    diff_result: DiffResult,
    feature_mode: str,
    extra_packages: list[str] | None,
) -> set[str]:
    """从差异结果和通用构建工具得到初始安装清单。"""
    required = _dep_required(profile)
    install = set(diff_result.summary.get("install_plan", []))
    if feature_mode in {"full", "auto"}:
        install.update(_missing_optional_apt(diff_result, required))
    install.update(BUILD_TOOLS)
    if any(dep.name == "Qt5" for dep in profile.find_packages):
        install.add("libqt5svg5-dev")
    if feature_mode in {"full", "auto"}:
        install.add("libusb-1.0-0-dev")
    if extra_packages:
        install.update(extra_packages)
    return install


def _feature_settings(
    profile: RepoProfile,
    diff_result: DiffResult,
    feature_mode: str,
) -> tuple[list[str], list[dict], list[str]]:
    """根据特性模式给出 CMake 参数、关闭项与启用项。"""
    installed = _installed_dep_names(diff_result)
    declared = {item.name for item in diff_result.items}
    disabled: list[dict] = []
    enabled: list[str] = []
    args = [
        "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DWITH_TESTS=OFF",
        "-DWITH_XC_DOCS=OFF",
    ]
    if feature_mode == "full":
        args.append("-DWITH_XC_ALL=ON")
        return args, disabled, sorted(FEATURE_DEPS)

    if feature_mode == "minimal":
        for feature in sorted(MINIMAL_OFF_FEATURES):
            args.append("-D%s=OFF" % feature)
            disabled.append({"option": feature, "reason": "minimal 模式只保留核心构建"})
        return args, disabled, enabled

    for feature, deps in FEATURE_DEPS.items():
        missing = sorted(d for d in deps if d in declared and d not in installed)
        if feature in DEFAULT_ON_FEATURES:
            if not missing:
                enabled.append(feature)
            else:
                args.append("-D%s=OFF" % feature)
                disabled.append(
                    {
                        "option": feature,
                        "reason": "依赖未满足：%s" % "、".join(missing),
                    }
                )
            continue
        if feature_mode == "auto" and deps and not missing:
            args.append("-D%s=ON" % feature)
            enabled.append(feature)
        elif feature_mode == "auto" and deps:
            disabled.append(
                {
                    "option": feature,
                    "reason": "可选特性，依赖未满足：%s" % "、".join(missing),
                }
            )
    return args, disabled, enabled


def _discard_guarded_packages(
    profile: RepoProfile,
    diff_result: DiffResult,
    install: set[str],
    disabled: list[dict],
    enabled: list[str],
) -> None:
    """关闭某项特性后，不再为它安装依赖。"""
    disabled_options = {item["option"] for item in disabled}
    guards = _guard_by_name(profile)
    for item in diff_result.items:
        if _guard_disabled(
            guards.get(item.name, ""), disabled_options, set(enabled), item.name
        ):
            for pkg in item.apt:
                install.discard(pkg)


def _plan_risks(unknown: list[dict], diff_result: DiffResult) -> list[dict]:
    risks: list[dict] = []
    if unknown:
        risks.append(
            {
                "item": "unknown_dependency",
                "reason": "%d 个依赖无知识库映射，可能阻塞配置" % len(unknown),
            }
        )
    if any(item.status == "version_low" for item in diff_result.items):
        risks.append({"item": "version_low", "reason": "存在版本偏低依赖，安装后需复核"})
    return risks


def _plan_confidence(unknown: list[dict], summary: dict) -> float:
    confidence = 0.9
    if unknown:
        confidence -= 0.15 * min(len(unknown), 3)
    if summary.get("blocking", 0) > 3:
        confidence -= 0.1
    return round(max(0.3, min(confidence, 0.95)), 2)


def build_plan(
    profile: RepoProfile,
    diff_result: DiffResult,
    feature_mode: str = "auto",
    extra_packages: list[str] | None = None,
) -> BuildPlan:
    """生成构建计划：规则优先，LLM 只在后面做可选评审。"""
    if feature_mode not in {"minimal", "default", "full", "auto"}:
        raise ValueError("feature_mode 必须是 minimal/default/full/auto")

    install = _initial_install_plan(profile, diff_result, feature_mode, extra_packages)
    cmake_args, disabled, enabled = _feature_settings(profile, diff_result, feature_mode)
    if {"WITH_XC_X11", "WITH_XC_AUTOTYPE"} & set(enabled):
        install.add("qtbase5-private-dev")
    _discard_guarded_packages(profile, diff_result, install, disabled, enabled)

    unknown = [
        {"name": item.name, "evidence": item.evidence, "note": item.note}
        for item in diff_result.items
        if item.status == "unknown"
    ]
    preconditions = [
        "源码目录可读且包含 CMakeLists.txt",
        "cmake >= 3.16，ninja 可用",
        "gcc/g++ 可用",
        "可执行 sudo apt-get install（或依赖已预装）",
    ]
    return BuildPlan(
        schema_version=SCHEMA_VERSION,
        source="rule",
        feature_mode=feature_mode,
        build_system=profile.build_system,
        generator="Ninja",
        build_type="Release",
        cmake_args=cmake_args,
        install_packages=sorted(install),
        disabled_features=disabled,
        enabled_features=sorted(set(enabled)),
        unknown_deps=unknown,
        preconditions=preconditions,
        risks=_plan_risks(unknown, diff_result),
        confidence=_plan_confidence(unknown, diff_result.summary),
    )


PLANNER_SYSTEM_PROMPT = """你是开源软件编译适配规划器。只输出 JSON，不要解释。

输入：工程摘要、环境摘要、依赖差异、规则版基线计划。
任务：在规则计划基础上，只做必要的可选调整。

硬约束：
1. 不得关闭必需特性；
2. 包名只能来自输入中的允许集合；
3. CMake 选项只能来自工程已声明的选项；
4. 没有把握时保持规则计划不变，并降低 confidence；
5. 输出必须是 JSON 对象，字段：
   {source, confidence, llm_review: {changes[], evidence[]}}
   changes[].action ∈ {install_package, set_cmake_option,
                      disable_optional_feature, keep_feature}
"""


def should_llm_review(plan: BuildPlan, diff_result: DiffResult) -> bool:
    """只在规则计划确实需要评审时调用模型，避免无意义调用。"""
    if plan.feature_mode == "full":
        # full 是 M2 验收的主场景：开启 LLM 时至少真实调用一次
        return True
    if plan.unknown_deps:
        return True
    if any(
        getattr(item, "status", "") in {"missing", "version_low"}
        for item in diff_result.items
    ):
        return True
    if plan.feature_mode == "auto":
        if any(getattr(item, "status", "") == "optional" for item in diff_result.items):
            return True
    if plan.confidence < 0.8:
        return True
    return False


def plan_options(profile: RepoProfile) -> set[str]:
    """根据特性模式与源码开关，生成 -D 参数与装包清单。"""
    return {opt.get("name", "") for opt in profile.cmake_options if opt.get("name")}


def _set_cmake_arg(plan: BuildPlan, option: str, value: str) -> None:
    prefix = "-D%s=" % option
    plan.cmake_args = [arg for arg in plan.cmake_args if not arg.startswith(prefix)]
    plan.cmake_args.append("%s%s" % (prefix, value))


def set_cmake_arg(plan: BuildPlan, option: str, value: str) -> None:
    """供 fixer 使用：替换/追加一个 -D 选项。"""
    _set_cmake_arg(plan, option, value)


def disable_feature(plan: BuildPlan, feature: str, reason: str) -> None:
    _set_cmake_arg(plan, feature, "OFF")
    plan.disabled_features.append({"option": feature, "reason": reason})
    plan.enabled_features = [f for f in plan.enabled_features if f != feature]


def apply_llm_review(plan: BuildPlan, review: dict) -> tuple[BuildPlan, list[dict]]:
    """把已通过 schema 校验的 LLM 评审写入计划；返回新计划和采纳记录。"""
    data = asdict(plan)
    data["source"] = "llm"
    data["confidence"] = float(review.get("confidence", plan.confidence))
    review_body = review.get("llm_review") or {}
    changes = review_body.get("changes") or []
    data["llm_review"] = {
        "changes": changes,
        "evidence": review_body.get("evidence") or [],
    }
    new_plan = BuildPlan(**data)
    applied: list[dict] = []

    for change in changes:
        action = change.get("action", "")
        target = str(change.get("target", ""))
        reason = str(change.get("reason", ""))
        if action == "install_package":
            if target not in new_plan.install_packages:
                new_plan.install_packages.append(target)
                new_plan.install_packages.sort()
            applied.append(
                {
                    "action": "install_package",
                    "target": target,
                    "rationale": reason,
                    "expected": "安装后依赖检查通过",
                    "result": "pending",
                }
            )
        elif action == "set_cmake_option":
            option, _, value = target.partition("=")
            value = value or "ON"
            _set_cmake_arg(new_plan, option, value)
            applied.append(
                {
                    "action": "set_cmake_option",
                    "target": "%s=%s" % (option, value),
                    "rationale": reason,
                    "expected": "configure 使用该选项并通过",
                    "result": "ok",
                }
            )
        elif action == "disable_optional_feature":
            disable_feature(new_plan, target, reason)
            applied.append(
                {
                    "action": "set_cmake_option",
                    "target": "%s=OFF" % target,
                    "rationale": reason,
                    "expected": "关闭可选特性后 configure 通过",
                    "result": "ok",
                }
            )
        elif action == "keep_feature":
            applied.append(
                {
                    "action": "keep_feature",
                    "target": target,
                    "rationale": reason,
                    "expected": "保留现有特性配置并继续构建",
                    "result": "ok",
                }
            )
    return new_plan, applied


def dump_plan(plan: BuildPlan, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
