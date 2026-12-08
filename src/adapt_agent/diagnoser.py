"""Diagnoser：把首错片段交给 LLM，产出可校验的 diagnosis。

模型只做判断；动作是否执行由 `fixer` 和 `pipeline` 决定。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .context import build_diagnosis_context, request_fields
from .schemas import normalize_diagnosis, validate_diagnosis

DIAGNOSER_SYSTEM_PROMPT = """你是开源软件编译错误诊断器。只输出 JSON。

输入：错误片段（带行号）、工程选项、已尝试动作、缺失包。
任务：判定错误类别（E1–E8），给出根因与恰好一个动作。

硬约束：
1. evidence 必须引用输入片段中的原文，不得改写；
2. evidence.file 只能是文件名，不能是路径；
3. 动作只能是：install_package / set_cmake_option /
   disable_optional_feature / lower_parallelism / rebuild_clean / escalate；
4. install_package 的包名必须来自输入允许集合；
5. 证据不足或没有把握时输出 escalate，confidence < 0.5；
6. 输出 schema：
   {error_class, error_class_name, evidence[], root_cause, actions[], confidence}
"""


@dataclass
class DiagnosisResult:
    ok: bool
    data: dict | None = None
    problems: list[str] = field(default_factory=list)
    error: str = ""
    status: str = ""
    call_id: str = ""
    latency_ms: int = 0
    context: dict | None = None


class Diagnoser:
    def __init__(self, client) -> None:
        self.client = client

    def diagnose(
        self,
        phase: str,
        error_text: str,
        options: list[str],
        allowed_packages: set[str],
        required_features: set[str] | None = None,
        attempts: list[dict] | None = None,
        missing_packages: list[str] | None = None,
        target_count: int = 0,
    ) -> DiagnosisResult:
        context = build_diagnosis_context(
            phase=phase,
            error_text=error_text,
            options=options,
            attempts=attempts,
            missing_packages=missing_packages,
            target_count=target_count,
        )
        user_text = json.dumps(context, ensure_ascii=False)
        result = self.client.complete_json(
            DIAGNOSER_SYSTEM_PROMPT,
            user_text,
            "diagnose",
            request_fields(context),
            user_text,
        )
        if not result.ok or result.data is None:
            return DiagnosisResult(
                ok=False,
                error=result.error,
                status=result.status,
                call_id=result.call_id,
                latency_ms=result.latency_ms,
                context=context,
            )
        normalized = normalize_diagnosis(result.data)
        problems = validate_diagnosis(
            normalized,
            set(options),
            allowed_packages,
            required_features or set(),
        )
        if problems:
            return DiagnosisResult(
                ok=False,
                data=result.data,
                problems=problems,
                status="invalid_output",
                call_id=result.call_id,
                latency_ms=result.latency_ms,
                context=context,
            )
        return DiagnosisResult(
            ok=True,
            data=normalized,
            status="ok",
            call_id=result.call_id,
            latency_ms=result.latency_ms,
            context=context,
        )


def save_diagnosis(out_dir: str | Path, seq: int, phase: str, result: DiagnosisResult) -> Path:
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / ("%04d-%s.json" % (seq, phase))
    payload = {
        "schema_version": 1,
        "seq": seq,
        "phase": phase,
        "status": result.status,
        "ok": result.ok,
        "call_id": result.call_id,
        "latency_ms": result.latency_ms,
        "problems": result.problems,
        "error": result.error,
        "diagnosis": result.data,
        "context": result.context,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
