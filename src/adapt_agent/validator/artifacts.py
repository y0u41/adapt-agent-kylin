"""产物识别与软件画像。"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING

from ..artifacts import collect_artifacts
from ..software_profile import build_software_profile, dump_software_profile

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def collect(pipe: "AdaptPipeline") -> None:
    t0 = time.monotonic()
    deb = pipe.state.get("deb", {}).get("path")
    report = collect_artifacts(pipe.out / "stage", deb)
    data = report.to_dict()
    data["main_binary"] = pipe.state.get("deb", {}).get("main_binary", "")
    (pipe.out / "artifacts.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pipe.mark(
        "artifacts",
        "ok",
        duration_s=round(time.monotonic() - t0, 3),
        total=report.summary.get("total", 0),
    )


def software_profile(pipe: "AdaptPipeline") -> None:
    t0 = time.monotonic()
    assert pipe.plan is not None
    artifacts = json.loads((pipe.out / "artifacts.json").read_text(encoding="utf-8"))
    profile = build_software_profile(
        pipe.src,
        pipe.out / "stage",
        artifacts,
        pipe.plan.to_dict(),
        env=pipe.env or {},
        binary_version=pipe.state.get("binary_version", ""),
    )
    dump_software_profile(profile, pipe.out / "software-profile.json")
    pipe.mark(
        "software-profile",
        "ok",
        duration_s=round(time.monotonic() - t0, 3),
        completeness=profile.get("completeness", {}).get("score", 0),
    )
