"""模型判断层：规划评审与失败诊断。

边界：模型只输出结构化 JSON；所有装包、改参数、清目录等副作用由确定性执行层完成。
本模块不定义阶段顺序，也不直接调用 shell。
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from .context import build_plan_context, request_fields
from .diagnoser import Diagnoser, save_diagnosis
from .fixer import apply_plan, plan_fix
from .llm import LLMConfig
from .planner import (
    PLANNER_SYSTEM_PROMPT,
    apply_llm_review,
    dump_plan,
    plan_options,
    should_llm_review,
)
from .schemas import normalize_plan_review, validate_plan_review

if TYPE_CHECKING:
    from .pipeline import AdaptPipeline


def _info(enabled: bool, available: bool, reason: str = "", **extra) -> dict:
    info = {
        "enabled": enabled,
        "available": available,
        "calls": 0,
        "adopted": 0,
        "fallback": 0,
        "reason": reason,
    }
    info.update(extra)
    return info


def _client_model(client, config: LLMConfig) -> tuple[str, str]:
    current = getattr(client, "config", config)
    return getattr(current, "model", config.model), getattr(current, "provider", config.provider)


def _apply_review(pipe: "AdaptPipeline", plan, client, result, audit, config) -> dict:
    """校验模型输出，采纳合法变更；不合法一律保留规则计划。"""
    assert pipe.profile is not None
    model, provider = _client_model(client, config)
    info = _info(
        True,
        True,
        calls=1,
        call_id=result.call_id,
        status=result.status,
        fallback=bool(result.fallback),
        adopted=0,
        model=model,
        provider=provider,
        audit=str(pipe.out / "audit" / "llm-calls.jsonl") if audit else "",
    )
    if not result.ok or result.data is None:
        info["reason"] = "llm_failed"
        info["error"] = result.error
        if audit:
            audit.write_redaction_report()
        return info

    review = normalize_plan_review(result.data)
    problems = validate_plan_review(
        review,
        plan_options(pipe.profile),
        pipe.allowed_packages(plan),
        set(plan.enabled_features),
    )
    if problems:
        info["reason"] = "invalid_output"
        info["validation_errors"] = problems
        if audit:
            audit.write_redaction_report()
        return info

    new_plan, applied = apply_llm_review(plan, review)
    pipe.plan = new_plan
    for item in applied:
        pipe.record_decision(
            item["action"],
            item["target"],
            item["rationale"],
            item["expected"],
            result=item["result"],
            phase="plan",
            evidence="audit/llm-calls.jsonl#%s" % result.call_id,
        )
    info["adopted"] = len(applied)
    info["changes"] = applied
    info["reason"] = "adopted" if applied else "no_change"
    if audit:
        audit.write_redaction_report()
    return info


def review_plan(pipe: "AdaptPipeline", plan) -> dict:
    """规则计划为基线；满足条件时让模型评审，失败或非法一律回退。"""
    client, audit, config = pipe.get_llm()
    config = config or LLMConfig.from_env()
    if client is None:
        pipe.state["llm"] = _info(
            config.enabled,
            False,
            "disabled_or_no_key",
            model=config.model,
            provider=config.provider,
        )
        return pipe.state["llm"]
    assert pipe.profile is not None and pipe.diff_result is not None

    if not should_llm_review(plan, pipe.diff_result):
        model, provider = _client_model(client, config)
        pipe.state["llm"] = _info(True, True, "not_needed", model=model, provider=provider)
        return pipe.state["llm"]

    context = build_plan_context(pipe.profile, pipe.diff_result, plan)
    user_text = json.dumps(context, ensure_ascii=False)
    result = client.complete_json(
        PLANNER_SYSTEM_PROMPT,
        user_text,
        "plan",
        request_fields(context),
        user_text,
    )
    pipe.state["llm"] = _apply_review(pipe, plan, client, result, audit, config)
    return pipe.state["llm"]


def _run_diagnosis(pipe: "AdaptPipeline", phase: str, result, audit):
    """调用诊断器并落盘；返回 (diagnosis, 证据路径)。"""
    client, _, _ = pipe.get_llm()
    assert client is not None and pipe.plan is not None and pipe.profile is not None
    diagnoser = Diagnoser(client)
    diagnosis = diagnoser.diagnose(
        phase=phase,
        error_text=pipe.failure_text(result),
        options=sorted(plan_options(pipe.profile)),
        allowed_packages=pipe.allowed_packages(pipe.plan),
        required_features=set(pipe.plan.enabled_features),
        attempts=_diagnosis_attempts(pipe.decisions),
        missing_packages=pipe.missing_packages(),
        target_count=0,
    )
    pipe.diagnosis_seq += 1
    path = save_diagnosis(pipe.out / "diagnosis", pipe.diagnosis_seq, phase, diagnosis)
    pipe.state.setdefault("diagnosis", []).append(
        {
            "seq": pipe.diagnosis_seq,
            "phase": phase,
            "path": str(path),
            "ok": diagnosis.ok,
            "status": diagnosis.status,
            "call_id": diagnosis.call_id,
            "problems": diagnosis.problems,
        }
    )
    pipe.save_state()
    if audit:
        audit.write_redaction_report()
    return diagnosis, path


def _diagnosis_attempts(decisions: list[dict]) -> list[dict]:
    """只把已执行的 diagnose 修复动作带入下一次诊断，排除 bootstrap/plan 的历史噪音。"""
    return [row for row in decisions if row.get("phase") == "diagnose"][-5:]


def _escalate_fix(pipe: "AdaptPipeline", phase: str, diagnosis, path, jobs: int):
    """已知动作之外的诊断结果统一转人工接管。"""
    pipe.record_decision(
        "escalate",
        phase,
        diagnosis.error or "；".join(diagnosis.problems) or "诊断失败",
        "人工查看诊断证据后处理",
        result="escalated",
        phase="diagnose",
        evidence=str(path),
    )
    return "escalate", jobs


def _apply_option_fix(pipe: "AdaptPipeline", phase: str, fix, data: dict, path) -> str:
    """CMake 选项类修复；对 Make/Meson/Autotools 无意义时直接转人工。"""
    assert pipe.plan is not None
    build_system = pipe.plan.build_system or (
        getattr(pipe.profile, "build_system", "") if pipe.profile else ""
    )
    if build_system != "cmake":
        # 改 CMake 选项对当前构建系统没有任何作用；记为升级而不是"修复成功"，
        # 避免在重试上限内空转。
        pipe.record_decision(
            "escalate",
            phase,
            "模型建议修改 CMake 选项，但当前构建系统是 %s" % (build_system or "未知"),
            "该动作对本项目无效；请人工确认后处理",
            result="escalated",
            phase="diagnose",
            evidence=str(path),
        )
        return "escalate"
    apply_plan(pipe.plan, fix, data.get("root_cause", ""))
    dump_plan(pipe.plan, pipe.out / "plan.json")
    target = fix.option if fix.kind == "cmake" else "%s=OFF" % fix.feature
    pipe.record_decision(
        "set_cmake_option",
        target,
        data.get("root_cause", ""),
        "重新 configure",
        result="ok",
        phase="diagnose",
        evidence=str(path),
    )
    return "configure"


def diagnose_and_fix(pipe: "AdaptPipeline", phase: str, result, paths, jobs: int):
    """失败后调用 Diagnoser + Fixer；返回 (下一步, jobs)。下一步：configure/build/escalate/None。"""
    client, audit, _ = pipe.get_llm()
    if client is None or pipe.plan is None or pipe.profile is None:
        return None, jobs
    diagnosis, path = _run_diagnosis(pipe, phase, result, audit)
    if not diagnosis.ok or diagnosis.data is None:
        return _escalate_fix(pipe, phase, diagnosis, path, jobs)
    data = diagnosis.data
    action = (data.get("actions") or [{}])[0]
    try:
        fix = plan_fix(action)
    except ValueError as exc:
        pipe.record_decision(
            "escalate",
            phase,
            str(exc),
            "人工查看诊断证据后处理",
            result="escalated",
            phase="diagnose",
            evidence=str(path),
        )
        return "escalate", jobs

    if fix.kind == "install":
        ok = bool(pipe.opt.install_deps) and pipe.apt_install(
            fix.packages, "logs/install-diagnose.log"
        ).ok
        pipe.record_decision(
            "install_package",
            " ".join(fix.packages),
            data.get("root_cause", ""),
            "安装后重新 configure",
            result="ok" if ok else "fail",
            phase="diagnose",
            evidence=str(path),
        )
        return ("configure" if ok else "escalate"), jobs
    if fix.kind in {"cmake", "disable"}:
        return _apply_option_fix(pipe, phase, fix, data, path), jobs
    if fix.kind == "jobs":
        pipe.record_decision(
            "lower_parallelism",
            "jobs=%d" % fix.jobs,
            data.get("root_cause", ""),
            "降低并发重试",
            result="ok",
            phase="diagnose",
            evidence=str(path),
        )
        return "build", fix.jobs
    if fix.kind == "clean":
        paths.ensure(fresh=True)
        pipe.record_decision(
            "rebuild_clean",
            "build/",
            data.get("root_cause", ""),
            "清理后重新 configure",
            result="ok",
            phase="diagnose",
            evidence=str(path),
        )
        return "configure", jobs
    return _escalate_fix(pipe, phase, diagnosis, path, jobs)
