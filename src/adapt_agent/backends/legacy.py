"""legacy 后端：把现有 AdaptPipeline 包装成引擎步骤，行为保持 v0.3 不变。

新引擎不 import 本模块；只有 CLI/入口在 `--engine=next` 时构造它。
"""

from __future__ import annotations

import sys
from pathlib import Path

from ..core.types import StepResult
from ..timeutil import now_iso as _now


class LegacyBackend:
    """把 AdaptPipeline 的阶段方法暴露给 Engine。"""

    def __init__(self, pipeline, dry_run: bool = False) -> None:
        self.pipeline = pipeline
        self.dry_run = dry_run

    @property
    def out_dir(self) -> Path:
        return Path(self.pipeline.out)

    def on_start(self) -> None:
        self.pipeline.state["options"] = {
            "feature_mode": self.pipeline.opt.feature_mode,
            "jobs": self.pipeline.opt.jobs,
            "install_deps": self.pipeline.opt.install_deps,
            "dry_run": self.pipeline.opt.dry_run,
            "fresh": self.pipeline.opt.fresh,
            "install_deb": self.pipeline.opt.install_deb,
            "manifest": self.pipeline.opt.manifest or "",
            "engine": "next",
        }
        self.pipeline.save_state()

    def steps(self):
        steps = [
            ("preflight", self.pipeline.preflight),
            ("analyze", self.pipeline.analyze),
            ("plan", self.pipeline.plan_build),
            ("install", self.pipeline.install_deps),
            ("configure", self.pipeline.configure),
            ("build", self.pipeline.build),
            ("install-stage", self.pipeline.install_stage),
            ("package", self.pipeline.package),
            ("artifacts", self.pipeline.artifacts),
            ("software-profile", self.pipeline.software_profile),
            ("verify", self.pipeline.verify),
            ("report", self.pipeline.report),
        ]
        if self.dry_run:
            steps = [s for s in steps if s[0] in {"preflight", "analyze", "plan", "report"}]
        return steps

    def should_skip(self, name: str) -> bool:
        if self.pipeline._can_resume(name):
            print("==> resume skip: %s" % name)
            self.pipeline._record_resume(name)
            return True
        return False

    def on_step_ok(self, name: str, result: StepResult) -> None:
        return None

    def on_failure(self, name: str, exc: BaseException) -> None:
        pipeline = self.pipeline
        pipeline.state.setdefault("errors", []).append(
            {"phase": name, "error": str(exc), "ts": _now()}
        )
        pipeline.state["status"] = "fail"
        pipeline.state["failed_phase"] = name
        pipeline.state["finished_at"] = _now()
        escalate_path = pipeline._write_escalate(name, exc)
        if escalate_path:
            pipeline.state["escalate"] = escalate_path.name
        pipeline.save_state()
        try:
            pipeline.report()
        except Exception as report_exc:  # noqa: BLE001 - 报告失败不掩盖原始错误
            print("警告：失败报告生成失败：%s" % report_exc, file=sys.stderr)
        if escalate_path:
            print("已生成交接文件: %s" % escalate_path)
        print("阶段失败 [%s]: %s" % (name, exc))

    def on_finish(self) -> None:
        pipeline = self.pipeline
        pipeline.state["finished_at"] = _now()
        pipeline.state["status"] = "ok"
        pipeline.save_state()


def run_with_engine(options) -> int:
    """构造 legacy 后端并用 Engine 执行；返回进程退出码。"""
    from ..core import Engine
    from ..pipeline import AdaptPipeline

    pipeline = AdaptPipeline(options)
    backend = LegacyBackend(pipeline, dry_run=options.dry_run)
    return Engine(backend).run()
