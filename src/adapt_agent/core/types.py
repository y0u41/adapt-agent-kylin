"""引擎层的结构化结果与失败面。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class StepResult:
    name: str
    status: str  # ok / fail / skipped
    exit_code: int = 0
    duration_s: float = 0.0
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Escalation:
    stage: str
    summary: str
    evidence: list[dict] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)
    needs_human: str = ""
