"""LLM 输出 schema 与白名单校验。

模型输出不能直接执行：先过这里，再交给 Fixer。
所有校验函数返回问题列表；空列表表示通过。
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath, PureWindowsPath

ERROR_CLASSES = {
    "E1": "missing_system_package",
    "E2": "missing_header_or_library",
    "E3": "cmake_option_conflict",
    "E4": "optional_feature_dependency",
    "E5": "parallel_or_oom",
    "E6": "dirty_build_cache",
    "E7": "toolchain_or_version",
    "E8": "unknown",
}

ACTION_TYPES = {
    "install_package",
    "set_cmake_option",
    "disable_optional_feature",
    "lower_parallelism",
    "rebuild_clean",
    "escalate",
}

PLAN_ACTIONS = {
    "install_package",
    "set_cmake_option",
    "disable_optional_feature",
    "keep_feature",
}

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{1,80}$")


def _is_basename(value: str) -> bool:
    if not value:
        return False
    if "/" in value or "\\" in value:
        return False
    return not (len(value) >= 2 and value[1] == ":")


def _check_confidence(value, minimum: float, problems: list[str]) -> None:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        problems.append("confidence 不是数字")
        return
    if not 0.0 <= confidence <= 1.0:
        problems.append("confidence 不在 0..1")
    elif confidence < minimum:
        problems.append("confidence %.2f 低于阈值 %.2f" % (confidence, minimum))


def normalize_plan_review(data: dict) -> dict:
    """兼容常见的模型输出变体，再做严格校验。"""
    if not isinstance(data, dict):
        return data
    normalized = dict(data)
    normalized.setdefault("source", "llm")
    review = normalized.get("llm_review")
    if not isinstance(review, dict):
        changes = normalized.get("changes")
        if isinstance(changes, list):
            review = {"changes": changes, "evidence": normalized.get("evidence", [])}
            normalized["llm_review"] = review
    review = normalized.get("llm_review")
    if isinstance(review, dict):
        changes = review.get("changes")
        if isinstance(changes, dict):
            review["changes"] = [changes]
        if isinstance(review.get("changes"), list):
            normalized["source"] = "llm"
            for change in review["changes"]:
                if not isinstance(change, dict):
                    continue
                if not change.get("reason"):
                    change["reason"] = "LLM 评审建议（模型未提供理由）"
                if not change.get("target"):
                    target = (
                        change.get("package")
                        or change.get("option")
                        or change.get("feature")
                        or ""
                    )
                    change["target"] = target
                if change.get("action") == "set_cmake_option" and "=" not in str(change.get("target", "")):
                    option = change.get("option")
                    value = change.get("value")
                    if option and value is not None:
                        change["target"] = "%s=%s" % (option, value)
    return normalized


def validate_plan_review(
    data: dict,
    allowed_options: set[str],
    allowed_packages: set[str],
    required_features: set[str] | None = None,
) -> list[str]:
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["输出不是 JSON 对象"]
    if data.get("source") != "llm":
        problems.append("source 必须是 llm")
    _check_confidence(data.get("confidence"), 0.60, problems)

    review = data.get("llm_review")
    if not isinstance(review, dict):
        return problems + ["缺少 llm_review 对象"]
    changes = review.get("changes")
    if not isinstance(changes, list):
        return problems + ["llm_review.changes 必须是数组"]
    required = required_features or set()

    for idx, change in enumerate(changes):
        prefix = "changes[%d]" % idx
        if not isinstance(change, dict):
            problems.append("%s 不是对象" % prefix)
            continue
        action = change.get("action", "")
        target = str(change.get("target", ""))
        if action not in PLAN_ACTIONS:
            problems.append("%s.action 不在白名单: %s" % (prefix, action))
            continue
        if not change.get("reason"):
            problems.append("%s 缺少 reason" % prefix)
        if action == "install_package":
            if target not in allowed_packages:
                problems.append("%s 包名不在允许集合: %s" % (prefix, target))
        elif action in {"set_cmake_option", "disable_optional_feature"}:
            option, sep, value = target.partition("=")
            if action == "set_cmake_option" and (not sep or not value):
                problems.append("%s set_cmake_option 的 target 必须是 OPTION=VALUE" % prefix)
            if action == "disable_optional_feature" and sep:
                problems.append("%s disable_optional_feature 的 target 不能带 =" % prefix)
            if option not in allowed_options:
                problems.append("%s 选项不在工程声明中: %s" % (prefix, option))
            if action == "disable_optional_feature" and option in required:
                problems.append("%s 不能关闭必需特性: %s" % (prefix, option))
        elif action == "keep_feature":
            if target not in allowed_options:
                problems.append("%s 选项不在工程声明中: %s" % (prefix, target))
    return problems


def _validate_action(
    idx: int,
    action: dict,
    allowed_options: set[str],
    allowed_packages: set[str],
    required_features: set[str],
) -> list[str]:
    problems: list[str] = []
    prefix = "actions[%d]" % idx
    kind = action.get("type", "")
    if kind not in ACTION_TYPES:
        return ["%s.type 不在白名单: %s" % (prefix, kind)]
    if kind == "install_package":
        packages = action.get("packages") or []
        if not isinstance(packages, list) or not packages:
            problems.append("%s.packages 不能为空" % prefix)
        elif len(packages) > 5:
            problems.append("%s.packages 一次最多 5 个" % prefix)
        for pkg in packages:
            if not isinstance(pkg, str) or not PACKAGE_RE.match(pkg):
                problems.append("%s.packages 包名格式非法: %s" % (prefix, pkg))
            elif pkg not in allowed_packages:
                problems.append("%s.packages 包名不在允许集合: %s" % (prefix, pkg))
    elif kind == "set_cmake_option":
        option = action.get("option", "")
        if option not in allowed_options:
            problems.append("%s.option 不在工程声明中: %s" % (prefix, option))
        if "value" not in action:
            problems.append("%s 缺少 value" % prefix)
    elif kind == "disable_optional_feature":
        feature = action.get("feature", "")
        if feature not in allowed_options:
            problems.append("%s.feature 不在工程声明中: %s" % (prefix, feature))
        if feature in required_features:
            problems.append("%s 不能关闭必需特性: %s" % (prefix, feature))
    elif kind == "lower_parallelism":
        try:
            jobs = int(action.get("jobs", 0))
        except (TypeError, ValueError):
            jobs = 0
        if jobs < 1:
            problems.append("%s.jobs 必须 >= 1" % prefix)
    elif kind == "escalate":
        if not action.get("reason"):
            problems.append("%s.escalate 缺少 reason" % prefix)
    return problems


ERROR_NAME_TO_CODE = {
    "missing_system_package": "E1",
    "missing_package": "E1",
    "missing_header_or_library": "E2",
    "missing_header": "E2",
    "missing_library": "E2",
    "cmake_option_conflict": "E3",
    "optional_feature_dependency": "E4",
    "parallel_or_oom": "E5",
    "oom": "E5",
    "dirty_build_cache": "E6",
    "toolchain_or_version": "E7",
    "unknown": "E8",
}

ACTION_ALIASES = {
    "install": "install_package",
    "install_packages": "install_package",
    "set_option": "set_cmake_option",
    "disable_feature": "disable_optional_feature",
    "lower_jobs": "lower_parallelism",
    "clean": "rebuild_clean",
}


def normalize_diagnosis(data: dict) -> dict:
    """兼容常见模型输出变体，再做严格校验。"""
    if not isinstance(data, dict):
        return data
    normalized = dict(data)
    raw_class = str(normalized.get("error_class", "")).strip()
    if raw_class not in ERROR_CLASSES:
        code = ERROR_NAME_TO_CODE.get(raw_class.lower(), "E8")
        normalized["error_class"] = code
    # 类别名以 error_class 为准，避免模型给出同义名称时被误判
    normalized["error_class_name"] = ERROR_CLASSES.get(
        normalized.get("error_class", ""), "unknown"
    )
    evidence = normalized.get("evidence")
    if isinstance(evidence, dict):
        evidence = [evidence]
        normalized["evidence"] = evidence
    if isinstance(evidence, list):
        for item in evidence:
            if isinstance(item, dict) and item.get("file"):
                item["file"] = PurePosixPath(str(item["file"]).replace("\\", "/")).name
    actions = normalized.get("actions")
    if isinstance(actions, dict):
        actions = [actions]
        normalized["actions"] = actions
    if isinstance(actions, list):
        for index, action in enumerate(actions):
            if isinstance(action, str):
                action = {"type": action}
                actions[index] = action
            if not isinstance(action, dict):
                continue
            if not action.get("type"):
                action["type"] = (
                    action.get("action")
                    or action.get("name")
                    or action.get("kind")
                    or ""
                )
            kind = str(action.get("type", ""))
            action["type"] = ACTION_ALIASES.get(kind, kind)
            if action["type"] == "install_package" and not action.get("packages"):
                package = action.get("package") or action.get("target")
                if package:
                    action["packages"] = [package]
            if action["type"] == "disable_optional_feature":
                feature = str(
                    action.get("feature")
                    or action.get("option")
                    or action.get("target")
                    or ""
                )
                action["feature"] = feature.split("=", 1)[0]
            if action["type"] == "set_cmake_option":
                option = str(
                    action.get("option") or action.get("target") or ""
                )
                value = action.get("value")
                if "=" in option and value is None:
                    option, value = option.split("=", 1)
                action["option"] = option
                if value is not None:
                    action["value"] = value
    return normalized


def validate_diagnosis(
    data: dict,
    allowed_options: set[str],
    allowed_packages: set[str],
    required_features: set[str] | None = None,
) -> list[str]:
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["输出不是 JSON 对象"]
    error_class = str(data.get("error_class", ""))
    if error_class not in ERROR_CLASSES:
        problems.append("error_class 必须是 E1..E8")
    if data.get("error_class_name") not in (None, ERROR_CLASSES.get(error_class)):
        problems.append("error_class_name 与 error_class 不匹配")
    if not data.get("root_cause"):
        problems.append("缺少 root_cause")
    _check_confidence(data.get("confidence"), 0.50, problems)

    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        problems.append("evidence 至少 1 条")
    else:
        for idx, item in enumerate(evidence):
            prefix = "evidence[%d]" % idx
            if not isinstance(item, dict):
                problems.append("%s 不是对象" % prefix)
                continue
            file_name = str(item.get("file", ""))
            if not _is_basename(file_name):
                problems.append("%s.file 只能是文件名，不能是路径: %s" % (prefix, file_name))
            line = item.get("line")
            if not isinstance(line, int) or line < 1:
                problems.append("%s.line 必须是正整数" % prefix)
            if not str(item.get("text", "")).strip():
                problems.append("%s.text 不能为空" % prefix)

    actions = data.get("actions")
    if not isinstance(actions, list) or len(actions) != 1:
        problems.append("actions 必须恰好 1 个")
    else:
        problems.extend(
            _validate_action(
                0, actions[0], allowed_options, allowed_packages, required_features or set()
            )
        )
    return problems
