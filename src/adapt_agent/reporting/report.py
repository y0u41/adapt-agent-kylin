"""报告层：汇总指标并生成 8 章适配报告。"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING

from ..adapt_report import write_adapt_report

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def report(pipe: "AdaptPipeline") -> None:
    t0 = time.monotonic()
    pipe.finalize_decisions()
    phases = pipe.state.get("phases", {})
    metrics = {
        "total_duration_s": round(
            sum(p.get("duration_s", 0) or 0 for p in phases.values()), 3
        ),
        "phases": {k: v.get("duration_s", 0) for k, v in phases.items()},
        "jobs": pipe.opt.jobs,
        "feature_mode": pipe.opt.feature_mode,
    }
    (pipe.out / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_adapt_report(pipe.out)
    pipe.mark("report", "ok", duration_s=round(time.monotonic() - t0, 3))
