"""构建阶段：配置、编译、暂存安装。

由构建系统适配器提供命令；本层只负责重试、修复与状态记录。
修复动作来自 resolver（按知识库装包）或 agent（LLM 诊断），这里不做任何依赖决策。
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from .. import logscan
from ..buildsystems.base import BuildPaths
from ..resolver.packages import diagnose_build_packages
from ..resolver.repair import repair_configure

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def configure(pipe: "AdaptPipeline", adapter) -> None:
    t0 = time.monotonic()
    assert pipe.plan is not None
    paths = BuildPaths(pipe.src, pipe.out / "build", pipe.out / "stage")
    paths.ensure(fresh=pipe.opt.fresh)
    cmake_args = list(pipe.plan.cmake_args)
    attempts = 0
    while True:
        attempts += 1
        result = adapter.configure(
            paths, cmake_args, pipe.runner, timeout=pipe.opt.configure_timeout
        )
        if result.ok:
            pipe.mark(
                "configure",
                "ok",
                duration_s=round(time.monotonic() - t0, 3),
                exit_code=0,
                log=result.log,
                attempts=attempts,
            )
            return
        repaired = repair_configure(pipe, result, cmake_args)
        if repaired and attempts < pipe.opt.max_repairs:
            continue
        if attempts < pipe.opt.max_repairs:
            action, _ = pipe.diagnose_and_fix("configure", result, paths, 0)
            if action == "configure":
                cmake_args[:] = list(pipe.plan.cmake_args) if pipe.plan else cmake_args
                continue
        pipe.mark(
            "configure",
            "fail",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=result.exit_code,
            log=result.log,
            attempts=attempts,
            errors=logscan.first_errors(result),
        )
        raise RuntimeError("configure 失败，见 %s" % result.log)


def build(pipe: "AdaptPipeline", adapter) -> None:
    t0 = time.monotonic()
    paths = BuildPaths(pipe.src, pipe.out / "build", pipe.out / "stage")
    jobs = max(1, pipe.opt.jobs)
    attempts = 0
    while True:
        attempts += 1
        result = adapter.build(
            paths, pipe.runner, jobs=jobs, timeout=pipe.opt.build_timeout
        )
        if result.ok:
            pipe.mark(
                "build",
                "ok",
                duration_s=round(time.monotonic() - t0, 3),
                exit_code=0,
                log=result.log,
                jobs=jobs,
                attempts=attempts,
            )
            return
        if logscan.is_oom(result) and jobs > 1:
            pipe.record_decision(
                "lower_parallelism",
                "jobs=%d" % (jobs - 1),
                "构建日志出现 OOM 特征",
                "降低并发后重试",
                result="ok",
            )
            jobs -= 1
            attempts -= 1  # OOM 降并发不计入修复轮次
            continue
        packages = (
            [] if pipe.opt.no_rule_repair else diagnose_build_packages(result.tail or "")
        )
        if packages and not pipe.opt.install_deps:
            packages = []
        if packages and attempts < pipe.opt.max_repairs:
            install = pipe.apt_install(packages, "logs/install-repair-build.log")
            pipe.record_decision(
                "install_package",
                " ".join(packages),
                "构建日志命中缺失头文件/库映射",
                "安装后重新 configure + build",
                result="ok" if install.ok else "fail",
            )
            if install.ok:
                cfg = adapter.configure(
                    paths,
                    pipe.plan.cmake_args if pipe.plan else [],
                    pipe.runner,
                    timeout=pipe.opt.configure_timeout,
                )
                if not cfg.ok:
                    break
                continue
        if attempts < pipe.opt.max_repairs:
            action, new_jobs = pipe.diagnose_and_fix("build", result, paths, jobs)
            if action == "build":
                jobs = max(1, new_jobs)
                continue
            if action == "configure":
                cfg = adapter.configure(
                    paths,
                    pipe.plan.cmake_args if pipe.plan else [],
                    pipe.runner,
                    timeout=pipe.opt.configure_timeout,
                )
                if cfg.ok:
                    continue
                break
        pipe.mark(
            "build",
            "fail",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=result.exit_code,
            log=result.log,
            attempts=attempts,
            oom=logscan.is_oom(result),
            errors=logscan.first_errors(result),
        )
        raise RuntimeError("build 失败，见 %s" % result.log)


def install_stage(pipe: "AdaptPipeline", adapter) -> None:
    t0 = time.monotonic()
    paths = BuildPaths(pipe.src, pipe.out / "build", pipe.out / "stage")
    paths.ensure(fresh=False)
    result = adapter.install(paths, pipe.runner, timeout=pipe.opt.install_timeout)
    if not result.ok:
        pipe.mark(
            "install-stage",
            "fail",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=result.exit_code,
            log=result.log,
        )
        raise RuntimeError("安装到暂存目录失败，见 %s" % result.log)
    pipe.mark(
        "install-stage",
        "ok",
        duration_s=round(time.monotonic() - t0, 3),
        exit_code=0,
        log=result.log,
    )
