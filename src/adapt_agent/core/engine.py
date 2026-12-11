"""编排引擎：只按步骤顺序执行，不关心具体构建系统。

后端（legacy / next）提供步骤与钩子；引擎负责计时、状态记录与失败中止。
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable, Protocol

from .types import StepResult


class EngineBackend(Protocol):
    @property
    def out_dir(self) -> Path: ...

    def steps(self) -> list[tuple[str, Callable[[], None]]]: ...
    def on_start(self) -> None: ...
    def should_skip(self, name: str) -> bool: ...
    def on_step_ok(self, name: str, result: StepResult) -> None: ...
    def on_failure(self, name: str, exc: BaseException) -> None: ...
    def on_finish(self) -> None: ...


class Engine:
    """最小编排器：顺序执行、失败即停、结果落盘。"""

    def __init__(self, backend: EngineBackend) -> None:
        self.backend = backend
        self.results: list[StepResult] = []
        self.out_dir = Path(backend.out_dir)

    def run(self) -> int:
        self.backend.on_start()
        for name, func in self.backend.steps():
            if self.backend.should_skip(name):
                self.results.append(StepResult(name=name, status="skipped"))
                continue
            started = time.monotonic()
            try:
                func()
            except Exception as exc:  # noqa: BLE001 - 编排层需要记录任意阶段失败
                result = StepResult(
                    name=name,
                    status="fail",
                    exit_code=1,
                    duration_s=round(time.monotonic() - started, 3),
                    error=str(exc),
                )
                self.results.append(result)
                self.backend.on_failure(name, exc)
                self._dump()
                return 1
            self.results.append(
                StepResult(
                    name=name,
                    status="ok",
                    duration_s=round(time.monotonic() - started, 3),
                )
            )
            self.backend.on_step_ok(name, self.results[-1])
        self.backend.on_finish()
        self._dump()
        return 0

    def _dump(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "engine": "next",
            "steps": [item.to_dict() for item in self.results],
        }
        (self.out_dir / "engine.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
