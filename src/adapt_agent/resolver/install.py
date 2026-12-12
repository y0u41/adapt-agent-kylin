"""依赖安装：按计划补齐 apt 包，装完重新探测、重算差异并复评计划。"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING

from ..apt import installed_packages, sudo_ok
from ..differ import build_decisions, diff, dump_decisions, dump_diff
from ..planner import apply_llm_review, build_plan, dump_plan
from ..prober import dump_env, probe

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def install_dependencies(pipe: "AdaptPipeline") -> None:
    t0 = time.monotonic()
    assert pipe.plan is not None
    assert pipe.profile is not None
    packages = list(pipe.plan.install_packages)
    skipped_requested = set(pipe.opt.skip_install_packages)
    if skipped_requested:
        packages = [p for p in packages if p not in skipped_requested]
    if pipe.opt.dry_run:
        pipe.mark("install", "skipped", reason="dry-run")
        return
    if not pipe.opt.install_deps:
        pipe.backfill_installed_decisions()
        pipe.mark("install", "skipped", reason="--no-install-deps")
        return

    installed_apt = pipe.installed_apt()
    packages = [p for p in packages if p not in installed_apt]
    if not packages:
        pipe.backfill_installed_decisions()
        reason = "依赖均已安装"
        if skipped_requested:
            reason = "跳过指定包: %s" % " ".join(sorted(skipped_requested))
        pipe.mark("install", "skipped", reason=reason)
        return

    if not sudo_ok():
        raise RuntimeError(
            "需要安装依赖但 sudo 未配置免密：%s；"
            "请按 docs/复赛/提交清单.md 第 5 节配置 NOPASSWD，"
            "或预装后加 --no-install-deps" % " ".join(packages)
        )

    result = pipe.apt_install(packages, "logs/install-deps.log")
    installed = set(packages) if result.ok else set()
    pipe.backfill_decisions(installed, result.ok)
    if not result.ok:
        pipe.mark(
            "install",
            "fail",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=result.exit_code,
            log=result.log,
        )
        tail = [line for line in (result.tail or "").splitlines() if line.strip()][-8:]
        tail_text = "；".join(tail) if tail else "无日志输出"
        raise RuntimeError("依赖安装失败（%s）：%s" % (result.log, tail_text))

    # 安装后重新探测、重新差异、重新计划
    env_dict = json.loads(
        dump_env(probe(), pipe.out / "env-snapshot.json").read_text(encoding="utf-8")
    )
    pipe.env = env_dict
    pipe.diff_result = diff(pipe.profile, env_dict, pipe.kb)
    dump_diff(pipe.diff_result, pipe.out / "deps-diff-after-install.json")
    new_decisions = build_decisions(pipe.diff_result)
    pipe.decisions = pipe.merge_decisions(pipe.decisions, new_decisions)
    dump_decisions(pipe.decisions, pipe.out / "decision-log.jsonl")
    previous_review = pipe.plan.llm_review if pipe.plan else None
    previous_confidence = pipe.plan.confidence if pipe.plan else 0.0
    pipe.plan = build_plan(
        pipe.profile,
        pipe.diff_result,
        feature_mode=pipe.opt.feature_mode,
        extra_packages=pipe.opt.extra_packages,
    )
    if pipe.opt.extra_cmake_args:
        pipe.plan.cmake_args.extend(pipe.opt.extra_cmake_args)
    if previous_review:
        pipe.plan, _ = apply_llm_review(
            pipe.plan,
            {"confidence": previous_confidence, "llm_review": previous_review},
        )
    dump_plan(pipe.plan, pipe.out / "plan.json")
    pipe.backfill_installed_decisions()
    pipe.mark(
        "install",
        "ok",
        duration_s=round(time.monotonic() - t0, 3),
        exit_code=result.exit_code,
        log=result.log,
        packages=packages,
    )
