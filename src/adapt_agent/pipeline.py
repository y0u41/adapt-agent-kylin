"""复赛 M1 编排：preflight → analyze → plan → install → configure → build → install → package → artifacts → profile → verify → report。

设计原则：
- 每个阶段写 state.json，失败可定位、可续跑；
- 所有外部命令走 CommandRunner，日志完整；
- 修复循环有上限（默认 3），不静默重试同一动作；
- 先做确定性闭环，LLM 在 M2 接入。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from . import builder
from .buildsystems import detect_build_system
from .adapt_report import write_adapt_report
from .artifacts import collect_artifacts, ldd_missing
from .audit import LLMCallAudit
from .context import build_plan_context, request_fields
from .differ import DiffResult, build_decisions, diff, dump_decisions, dump_diff, load_kb
from .diagnoser import Diagnoser, save_diagnosis
from .fixer import apply_plan, plan_fix
from .llm import LLMClient, LLMConfig
from .packager import (
    DebMeta,
    build_deb,
    deb_fields,
    detect_architecture,
    detect_package_name,
    detect_version,
    find_main_binary,
    ldd_depends,
    shlibs_depends,
)
from .planner import (
    PLANNER_SYSTEM_PROMPT,
    BuildPlan,
    apply_llm_review,
    build_plan,
    dump_plan,
    plan_options,
    should_llm_review,
)
from .schemas import normalize_plan_review, validate_plan_review
from .prober import dump_env, probe
from .profiler import RepoProfile, dump_profile as dump_repo_profile
from .profiler import profile_repo
from .reporter import render, write_report
from .runner import CommandRunner, which
from .software_profile import build_software_profile, dump_profile
from .timeutil import now_iso as _now


@dataclass
class AdaptOptions:
    src: str
    out: str
    feature_mode: str = "auto"
    jobs: int = 2
    install_deps: bool = True
    dry_run: bool = False
    fresh: bool = False
    install_deb: bool = False
    verify: bool = True
    env_replay: str | None = None
    kb: str | None = None
    manifest: str | None = None
    allow_unverified: bool = False
    llm_client: object | None = None
    extra_cmake_args: list[str] = field(default_factory=list)
    skip_install_packages: list[str] = field(default_factory=list)
    no_rule_repair: bool = False
    extra_packages: list[str] = field(default_factory=list)
    configure_timeout: int = 300
    build_timeout: int = 7200
    install_timeout: int = 300
    max_repairs: int = 3
    engine: str = "legacy"


# 头文件 / 库名 → apt 包：构建失败时的保守映射，命中才装，未命中就升级。
HEADER_PACKAGES = {
    "openssl/": "libssl-dev",
    "botan-2/": "libbotan-2-dev",
    "argon2.h": "libargon2-dev",
    "minizip/": "libminizip-dev",
    "qrencode.h": "libqrencode-dev",
    "winscard.h": "libpcsclite-dev",
    "readline/": "libreadline-dev",
    "zlib.h": "zlib1g-dev",
    "quazip": "libquazip5-dev",
    "microhttpd.h": "libmicrohttpd-dev",
    "X11/": "libx11-dev",
    "X11/extensions/XTest.h": "libxtst-dev",
    "X11/extensions/XInput2.h": "libxi-dev",
    "qpa/qplatformnativeinterface.h": "qtbase5-private-dev",
}

LIB_PACKAGES = {
    "botan-2": "libbotan-2-dev",
    "argon2": "libargon2-dev",
    "minizip": "libminizip-dev",
    "qrencode": "libqrencode-dev",
    "pcsclite": "libpcsclite-dev",
    "readline": "libreadline-dev",
    "z": "zlib1g-dev",
    "quazip5": "libquazip5-dev",
    "microhttpd": "libmicrohttpd-dev",
    "X11": "libx11-dev",
    "Xtst": "libxtst-dev",
    "Xi": "libxi-dev",
    "ssl": "libssl-dev",
    "crypto": "libssl-dev",
}

MISSING_DEP_PATTERNS = [
    re.compile(r"Could NOT find ([A-Za-z0-9_]+)"),
    re.compile(r'Could not find a package configuration file provided by "([^"]+)"'),
    re.compile(r'Package "([^"]+)" not found'),
]


HASH_SKIP_DIRS = {
    ".git", ".svn", ".hg", "build", "_build", "node_modules",
    "__pycache__", ".pytest_cache", "dist", "stage",
}


def hash_tree(root: Path) -> str:
    """计算源码树的内容哈希（跳过构建目录与 VCS 目录）。"""
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel_path = path.relative_to(root)
        if any(part in HASH_SKIP_DIRS for part in rel_path.parts[:-1]):
            continue
        rel = str(rel_path).replace(os.sep, "/")
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        try:
            h.update(path.read_bytes())
        except OSError:
            continue
        h.update(b"\0")
    return h.hexdigest()


def _mem_total() -> str:
    try:
        text = Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"MemTotal:\s+(\d+)\s+kB", text)
        if m:
            return "%.1f GB" % (int(m.group(1)) / 1024 / 1024)
    except OSError:
        pass
    return ""


def _disk_free(path: Path) -> str:
    try:
        usage = shutil.disk_usage(path)
        return "%.1f GB free / %.1f GB" % (usage.free / 1e9, usage.total / 1e9)
    except OSError:
        return ""


class AdaptPipeline:
    def __init__(self, options: AdaptOptions) -> None:
        self.opt = options
        self.src = Path(options.src).resolve()
        self.out = Path(options.out).resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "logs").mkdir(parents=True, exist_ok=True)
        self.state_path = self.out / "state.json"
        self.state = self._new_state() if options.fresh else self._load_state()
        # log_dir 用 out 根目录；调用方传 "logs/xxx.log"，避免出现 logs/logs/
        self.runner = CommandRunner(
            self.out,
            events_path=self.out / "events.jsonl",
            default_timeout=600,
        )
        self.kb = load_kb(Path(options.kb)) if options.kb else load_kb()
        self.profile: RepoProfile | None = None
        self.env: dict | None = None
        self.diff_result: DiffResult | None = None
        self.plan: BuildPlan | None = None
        self.decisions: list[dict] = []
        self.manifest_data: dict | None = None
        self.llm_client = options.llm_client
        self.llm_audit = None
        self.llm_config: LLMConfig | None = None
        self.diagnosis_seq = 0

    # ---------- state ----------
    def _new_state(self) -> dict:
        return {
            "schema_version": 1,
            "src": str(self.src),
            "out": str(self.out),
            "started_at": _now(),
            "phases": {},
        }

    def _load_state(self) -> dict:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return self._new_state()

    def save_state(self) -> None:
        """把当前状态写入 state.json，并刷新 updated_at。"""
        self.state["updated_at"] = _now()
        self.state_path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def mark(self, name: str, status: str, **extra) -> None:
        """记录阶段状态与附加字段；None 值不写入，避免污染历史字段。"""
        info = self.state.setdefault("phases", {}).setdefault(name, {})
        info["status"] = status
        info["updated_at"] = _now()
        info.update({k: v for k, v in extra.items() if v is not None})
        self.save_state()

    # ---------- phases ----------
    def _input_hash(self, src_hash: str) -> dict:
        manifest_hash = ""
        if self.manifest_data:
            manifest_hash = self.manifest_data.get("manifest_hash", "")
        return {
            "source_sha256": src_hash,
            "tool_version": __version__,
            "manifest_hash": manifest_hash,
            "feature_mode": self.opt.feature_mode,
            "extra_cmake_args": list(self.opt.extra_cmake_args),
            "extra_packages": sorted(self.opt.extra_packages),
            "skip_install_packages": sorted(self.opt.skip_install_packages),
            "install_deb": self.opt.install_deb,
            "llm_enabled": LLMConfig.from_env().enabled,
        }

    def _can_resume(self, phase: str) -> bool:
        if self.opt.fresh or not self.state.get("input_hash"):
            return False
        if phase in {"preflight", "analyze", "plan", "install", "report"}:
            return False
        if self.state.get("phases", {}).get(phase, {}).get("status") != "ok":
            return False
        out = self.out
        if phase == "configure":
            return (out / "build" / "build.ninja").exists() or (out / "build" / "CMakeCache.txt").exists()
        if phase == "build":
            return (out / "build").exists() and any((out / "build").iterdir())
        if phase == "install-stage":
            return (out / "stage").exists() and any((out / "stage").iterdir())
        if phase == "package":
            deb = (self.state.get("deb") or {}).get("path", "")
            return bool(deb and Path(deb).exists())
        if phase == "artifacts":
            return (out / "artifacts.json").exists()
        if phase == "software-profile":
            return (out / "software-profile.json").exists()
        if phase == "verify":
            return (out / "verify.json").exists()
        return False

    def _record_resume(self, phase: str) -> None:
        self._record_decision(
            "resume_skip",
            phase,
            "input_hash 匹配且产物存在",
            "跳过该阶段，复用已有产物",
            result="skipped",
            phase="resume",
            evidence="state.json#input_hash",
        )

    def _manifest_candidates(self) -> list[Path]:
        candidates: list[Path] = []
        if self.opt.manifest:
            candidates.append(Path(self.opt.manifest))
        candidates.append(self.out.parent / "bootstrap" / "env-manifest.json")
        candidates.append(self.out / "env-manifest.json")
        return candidates

    def _check_manifest_gate(self) -> None:
        """bootstrap 门禁：没有通过校验的 env-manifest 就不允许构建。"""
        manifest_path: Path | None
        if self.opt.manifest:
            manifest_path = Path(self.opt.manifest)
            if not manifest_path.exists():
                raise RuntimeError("指定的 env-manifest 不存在: %s" % manifest_path)
        else:
            manifest_path = next(
                (p for p in self._manifest_candidates() if p.exists()), None
            )
        if manifest_path is None:
            raise RuntimeError(
                "缺少 env-manifest，拒绝构建。先运行：\n"
                "  bash run.sh bootstrap --src %s --out %s"
                % (self.src, self.out.parent / "bootstrap")
            )
        from .env_manifest import load_manifest, validate_manifest
        from .verify_env import verify

        manifest = load_manifest(manifest_path)
        self.manifest_data = manifest
        problems = validate_manifest(manifest)
        if problems:
            raise RuntimeError("env-manifest 校验失败：%s" % "；".join(problems))
        expected_root = (manifest.get("source") or {}).get("root", "")
        if expected_root and Path(expected_root).resolve() != self.src:
            raise RuntimeError(
                "env-manifest 对应源码 %s，与当前 %s 不一致；请重跑 bootstrap"
                % (expected_root, self.src)
            )

        bootstrap_path = manifest_path.parent / "bootstrap.json"
        if bootstrap_path.exists():
            try:
                bootstrap = json.loads(bootstrap_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                bootstrap = {}
            if bootstrap and not bootstrap.get("ready", False):
                raise RuntimeError(
                    "bootstrap 未通过（%s）；先修复环境再构建" % bootstrap_path
                )

        mode = "full" if self.opt.feature_mode in {"full", "auto"} else "minimal"
        result = verify(manifest, mode, src=self.src)
        (self.out / "verify-env.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.state["manifest"] = {
            "path": str(manifest_path),
            "hash": manifest.get("manifest_hash", ""),
            "tool_version": manifest.get("tool_version", ""),
            "profile": mode,
            "verify_ok": result.get("ok", False),
        }
        if not result.get("ok"):
            raise RuntimeError(
                "环境不满足 %s 构建：%s" % (mode, "；".join(result.get("failures", [])))
            )

    def preflight(self) -> None:
        """启动前检查：目录、工具链、env-manifest 门禁与输入指纹。"""
        t0 = time.monotonic()
        if not self.opt.dry_run and not self.opt.allow_unverified:
            self._check_manifest_gate()
        problems: list[str] = []
        warnings: list[str] = []
        if not self.src.is_dir():
            problems.append("源码目录不存在: %s" % self.src)
            required_tools = {"gcc", "g++", "pkg-config"}
        else:
            adapter = detect_build_system(self.src)
            if adapter is None:
                problems.append(
                    "源码目录缺少 CMakeLists.txt（当前仅支持 CMake）: %s" % self.src
                )
                required_tools = {"gcc", "g++", "pkg-config"}
            else:
                required_tools = set(adapter.required_tools()) | {"gcc", "g++", "pkg-config"}
        for tool in sorted(required_tools):
            if which(tool) is None:
                problems.append("缺少工具: %s" % tool)
        if which("dpkg-deb") is None:
            problems.append("缺少 dpkg-deb（无法打包）")
        free = shutil.disk_usage(self.out).free if self.out.exists() else 0
        if free and free < 2 * 1024**3:
            problems.append("输出目录可用空间不足 2 GB")

        if not self.opt.dry_run:
            src_hash = hash_tree(self.src)
            self.state["source_sha256"] = src_hash
            expected = self._input_hash(src_hash)
            existing = self.state.get("input_hash")
            if existing and existing != expected:
                raise RuntimeError(
                    "input_hash 不一致（源码/参数/manifest/工具版本变化）；"
                    "请加 --fresh 重新开始，或恢复同一输入"
                )
            self.state["input_hash"] = expected
        self.state["environment"] = {
            "os_release": _os_release(),
            "kernel": os.uname().release if hasattr(os, "uname") else "",
            "arch": os.uname().machine if hasattr(os, "uname") else "",
            "mem_total": _mem_total(),
            "disk": _disk_free(self.out),
            "tools": {t: which(t) or "" for t in ("cmake", "ninja", "gcc", "g++", "pkg-config", "dpkg-deb", "dpkg-shlibdeps")},
        }
        self.state["preflight"] = {"problems": problems, "warnings": warnings}
        self.save_state()
        if problems:
            raise RuntimeError("；".join(problems))
        self.mark("preflight", "ok", duration_s=round(time.monotonic() - t0, 3))

    def analyze(self) -> None:
        """源码感知与环境探测，产出 repo-profile、env-snapshot、deps-diff 与决策日志。"""
        t0 = time.monotonic()
        self.profile = profile_repo(str(self.src))
        dump_repo_profile(self.profile, self.out / "repo-profile.json")
        if self.opt.env_replay:
            env_dict = json.loads(Path(self.opt.env_replay).read_text(encoding="utf-8"))
            (self.out / "env-snapshot.json").write_text(
                json.dumps(env_dict, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        else:
            env_dict = json.loads(
                dump_env(probe(), self.out / "env-snapshot.json").read_text(encoding="utf-8")
            )
        self.env = env_dict
        self.diff_result = diff(self.profile, env_dict, self.kb)
        dump_diff(self.diff_result, self.out / "deps-diff.json")
        self.decisions = build_decisions(self.diff_result)
        dump_decisions(self.decisions, self.out / "decision-log.jsonl")
        write_report(
            render(self.profile, self.diff_result, env_dict, str(self.src)),
            self.out / "analysis-report.md",
        )
        self.mark("analyze", "ok", duration_s=round(time.monotonic() - t0, 3))

    def _llm_allowed_packages(self, plan: BuildPlan) -> set[str]:
        packages = set(plan.install_packages)
        for entry in self.kb.get("mappings", []):
            packages.update(entry.get("apt", []))
        if self.manifest_data:
            for profile in (self.manifest_data.get("profiles") or {}).values():
                packages.update(profile.get("apt", []))
        return packages

    def _get_llm(self):
        """共享一个客户端/审计，保证 plan 与 diagnose 的 call_id 连续。"""
        if self.opt.llm_client is not None:
            return self.opt.llm_client, self.llm_audit, self.llm_config
        if self.llm_config is None:
            self.llm_config = LLMConfig.from_env()
        if not self.llm_config.available:
            return None, None, self.llm_config
        if self.llm_audit is None:
            self.llm_audit = LLMCallAudit(
                self.out / "audit", self.llm_config.provider, self.llm_config.model
            )
        if self.llm_client is None:
            self.llm_client = LLMClient(self.llm_config, self.llm_audit)
        return self.llm_client, self.llm_audit, self.llm_config

    def _review_plan_with_llm(self, plan: BuildPlan) -> dict:
        """规则计划为基线；满足条件时让 LLM 评审，失败/非法一律回退。"""
        client, audit, config = self._get_llm()
        config = config or LLMConfig.from_env()
        if client is None:
            info = {
                "enabled": config.enabled,
                "available": False,
                "calls": 0,
                "adopted": 0,
                "fallback": 0,
                "reason": "disabled_or_no_key",
                "model": config.model,
                "provider": config.provider,
            }
            self.state["llm"] = info
            return info
        assert self.profile is not None and self.diff_result is not None
        if not should_llm_review(plan, self.diff_result):
            info = {
                "enabled": True,
                "available": True,
                "calls": 0,
                "adopted": 0,
                "fallback": 0,
                "reason": "not_needed",
                "model": getattr(getattr(client, "config", None), "model", config.model),
                "provider": getattr(getattr(client, "config", None), "provider", config.provider),
            }
            self.state["llm"] = info
            return info

        context = build_plan_context(self.profile, self.diff_result, plan)
        user_text = json.dumps(context, ensure_ascii=False)
        result = client.complete_json(
            PLANNER_SYSTEM_PROMPT,
            user_text,
            "plan",
            request_fields(context),
            user_text,
        )
        client_config = getattr(client, "config", config)
        info = {
            "enabled": True,
            "available": True,
            "calls": 1,
            "call_id": result.call_id,
            "status": result.status,
            "fallback": bool(result.fallback),
            "adopted": 0,
            "model": getattr(client_config, "model", config.model),
            "provider": getattr(client_config, "provider", config.provider),
            "audit": str(self.out / "audit" / "llm-calls.jsonl") if audit else "",
        }
        if not result.ok or result.data is None:
            info["reason"] = "llm_failed"
            info["error"] = result.error
            self.state["llm"] = info
            if audit:
                audit.write_redaction_report()
            return info

        allowed_options = plan_options(self.profile)
        allowed_packages = self._llm_allowed_packages(plan)
        required_features = set(plan.enabled_features)
        review = normalize_plan_review(result.data)
        problems = validate_plan_review(
            review, allowed_options, allowed_packages, required_features
        )
        if problems:
            info["reason"] = "invalid_output"
            info["validation_errors"] = problems
            self.state["llm"] = info
            if audit:
                audit.write_redaction_report()
            return info

        new_plan, applied = apply_llm_review(plan, review)
        self.plan = new_plan
        for item in applied:
            self._record_decision(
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
        self.state["llm"] = info
        if audit:
            audit.write_redaction_report()
        return info

    def _failure_text(self, result, max_bytes: int = 200_000) -> str:
        try:
            path = Path(result.log)
            size = path.stat().st_size
            with path.open("rb") as fh:
                if size > max_bytes:
                    fh.seek(-max_bytes, 2)
                return fh.read().decode("utf-8", errors="replace")
        except OSError:
            return getattr(result, "tail", "") or ""

    def _missing_packages(self) -> list[str]:
        packages: set[str] = set()
        diff_result = self.diff_result
        items = list(diff_result.items) if diff_result is not None else []
        for item in items:
            if getattr(item, "status", "") not in {"missing", "unknown"}:
                continue
            apt = getattr(item, "apt", []) or []
            packages.update(apt or [getattr(item, "name", "")])
        return sorted(p for p in packages if p)

    def _installed_apt(self) -> set[str]:
        """当前环境里已安装的 apt 包集合（env 可能尚未探测）。"""
        env = self.env or {}
        apt = env.get("apt") if isinstance(env, dict) else None
        return set(apt) if isinstance(apt, dict) else set()

    def _diagnose_and_fix(self, phase: str, result, paths, jobs: int) -> tuple[str | None, int]:
        """失败后调用 Diagnoser + Fixer；返回 (下一步, jobs)。

        下一步：configure / build / escalate / None（表示没调用或无法处理）
        """
        client, audit, _ = self._get_llm()
        if client is None or self.plan is None or self.profile is None:
            return None, jobs
        options = sorted(plan_options(self.profile))
        diagnoser = Diagnoser(client)
        diagnosis = diagnoser.diagnose(
            phase=phase,
            error_text=self._failure_text(result),
            options=options,
            allowed_packages=self._llm_allowed_packages(self.plan),
            required_features=set(self.plan.enabled_features),
            attempts=self.decisions[-5:],
            missing_packages=self._missing_packages(),
            target_count=0,
        )
        self.diagnosis_seq += 1
        path = save_diagnosis(self.out / "diagnosis", self.diagnosis_seq, phase, diagnosis)
        info = {
            "seq": self.diagnosis_seq,
            "phase": phase,
            "path": str(path),
            "ok": diagnosis.ok,
            "status": diagnosis.status,
            "call_id": diagnosis.call_id,
            "problems": diagnosis.problems,
        }
        self.state.setdefault("diagnosis", []).append(info)
        self.save_state()
        if audit:
            audit.write_redaction_report()

        if not diagnosis.ok or diagnosis.data is None:
            reason = diagnosis.error or "；".join(diagnosis.problems) or "诊断失败"
            self._record_decision(
                "escalate",
                phase,
                reason,
                "人工查看诊断证据后处理",
                result="escalated",
                phase="diagnose",
                evidence=str(path),
            )
            return "escalate", jobs

        data = diagnosis.data
        action = (data.get("actions") or [{}])[0]
        try:
            fix = plan_fix(action)
        except ValueError as exc:
            self._record_decision(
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
            if not self.opt.install_deps:
                ok = False
            else:
                ok = self._apt_install(fix.packages, "logs/install-diagnose.log").ok
            self._record_decision(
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
            apply_plan(self.plan, fix, data.get("root_cause", ""))
            dump_plan(self.plan, self.out / "plan.json")
            target = fix.option if fix.kind == "cmake" else "%s=OFF" % fix.feature
            self._record_decision(
                "set_cmake_option",
                target,
                data.get("root_cause", ""),
                "重新 configure",
                result="ok",
                phase="diagnose",
                evidence=str(path),
            )
            return "configure", jobs
        if fix.kind == "jobs":
            self._record_decision(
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
            self._record_decision(
                "rebuild_clean",
                "build/",
                data.get("root_cause", ""),
                "清理后重新 configure",
                result="ok",
                phase="diagnose",
                evidence=str(path),
            )
            return "configure", jobs

        reason = fix.reason or data.get("root_cause", "")
        self._record_decision(
            "escalate",
            phase,
            reason,
            "人工处理；证据见 %s" % path,
            result="escalated",
            phase="diagnose",
            evidence=str(path),
        )
        return "escalate", jobs

    def plan_build(self) -> None:
        """基于差异结果生成构建计划，并在允许时做一次 LLM 评审。"""
        t0 = time.monotonic()
        assert self.profile is not None and self.diff_result is not None
        self.plan = build_plan(
            self.profile,
            self.diff_result,
            feature_mode=self.opt.feature_mode,
            extra_packages=self.opt.extra_packages,
        )
        if self.opt.extra_cmake_args:
            self.plan.cmake_args.extend(self.opt.extra_cmake_args)
        llm_info = self._review_plan_with_llm(self.plan)
        dump_plan(self.plan, self.out / "plan.json")
        self.mark(
            "plan",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            install_packages=self.plan.install_packages,
            feature_mode=self.plan.feature_mode,
            llm=llm_info,
        )

    def install_deps(self) -> None:
        """按计划补齐 apt 依赖；装完重新探测、重算差异并复评计划。"""
        t0 = time.monotonic()
        assert self.plan is not None
        assert self.profile is not None
        packages = list(self.plan.install_packages)
        skipped_requested = set(self.opt.skip_install_packages)
        if skipped_requested:
            packages = [p for p in packages if p not in skipped_requested]
        if self.opt.dry_run:
            self.mark("install", "skipped", reason="dry-run")
            return
        if not self.opt.install_deps:
            self._backfill_installed_decisions()
            self.mark("install", "skipped", reason="--no-install-deps")
            return
        installed_apt = self._installed_apt()
        packages = [p for p in packages if p not in installed_apt]
        if not packages:
            self._backfill_installed_decisions()
            reason = "依赖均已安装"
            if skipped_requested:
                reason = "跳过指定包: %s" % " ".join(sorted(skipped_requested))
            self.mark("install", "skipped", reason=reason)
            return
        if which("sudo") is None:
            raise RuntimeError(
                "需要安装依赖但缺少 sudo：%s；请预装后加 --no-install-deps"
                % " ".join(packages)
            )
        _run_capture(["sudo", "-k"])
        code, out, err = _run_capture(
            ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "--version"]
        )
        if code != 0:
            detail_lines = (err or out).strip().splitlines()
            detail_text = detail_lines[-1] if detail_lines else "sudo -n 失败"
            raise RuntimeError(
                "需要安装依赖但 sudo 未配置免密：%s；"
                "请按 docs/复赛/执行卡.md 第 0.4 节配置 NOPASSWD，"
                "或预装后加 --no-install-deps" % detail_text
            )
        result = self._apt_install(packages, "logs/install-deps.log")
        installed = set(packages) if result.ok else set()
        self._backfill_decisions(installed, result.ok)
        if not result.ok:
            self.mark("install", "fail", duration_s=round(time.monotonic() - t0, 3), exit_code=result.exit_code, log=result.log)
            tail = [line for line in (result.tail or "").splitlines() if line.strip()][-8:]
            tail_text = "；".join(tail) if tail else "无日志输出"
            raise RuntimeError("依赖安装失败（%s）：%s" % (result.log, tail_text))
        # 安装后重新探测、重新差异、重新计划
        env_dict = json.loads(
            dump_env(probe(), self.out / "env-snapshot.json").read_text(encoding="utf-8")
        )
        self.env = env_dict
        self.diff_result = diff(self.profile, env_dict, self.kb)
        dump_diff(self.diff_result, self.out / "deps-diff-after-install.json")
        new_decisions = build_decisions(self.diff_result)
        self.decisions = self._merge_decisions(self.decisions, new_decisions)
        dump_decisions(self.decisions, self.out / "decision-log.jsonl")
        previous_review = self.plan.llm_review if self.plan else None
        previous_confidence = self.plan.confidence if self.plan else 0.0
        self.plan = build_plan(
            self.profile,  # type: ignore[arg-type]
            self.diff_result,
            feature_mode=self.opt.feature_mode,
            extra_packages=self.opt.extra_packages,
        )
        if self.opt.extra_cmake_args:
            self.plan.cmake_args.extend(self.opt.extra_cmake_args)
        if previous_review:
            self.plan, _ = apply_llm_review(
                self.plan,
                {"confidence": previous_confidence, "llm_review": previous_review},
            )
        dump_plan(self.plan, self.out / "plan.json")
        self._backfill_installed_decisions()
        self.mark(
            "install",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=result.exit_code,
            log=result.log,
            packages=packages,
        )

    def _apt_install(self, packages: list[str], log_name: str):
        cmd = ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", *packages]
        result = self.runner.run(cmd, log_name, timeout=1800)
        if not result.ok and "Unable to locate package" in (result.tail or ""):
            self.runner.run(["sudo", "-n", "apt-get", "update"], "logs/apt-update.log", timeout=900)
            result = self.runner.run(cmd, log_name, timeout=1800)
        return result

    def _backfill_decisions(self, installed: set[str], ok: bool) -> None:
        for d in self.decisions:
            if d.get("action") == "install_package" and d.get("target") in installed:
                d["result"] = "ok" if ok else "fail"
                d["executed_at"] = _now()
        dump_decisions(self.decisions, self.out / "decision-log.jsonl")

    def _backfill_installed_decisions(self) -> None:
        """把目标包已经在环境里的 install_package 决策回填为 ok。"""
        installed = self._installed_apt()
        changed = False
        for decision in self.decisions:
            if (
                decision.get("action") == "install_package"
                and decision.get("result") == "pending"
                and decision.get("target") in installed
            ):
                decision["result"] = "ok"
                decision["executed_at"] = _now()
                changed = True
        if changed:
            dump_decisions(self.decisions, self.out / "decision-log.jsonl")

    def _finalize_decisions(self) -> None:
        """报告前收口：最终不允许 decision-log 残留 pending。"""
        installed = self._installed_apt()
        changed = False
        for decision in self.decisions:
            if decision.get("result") != "pending":
                continue
            action = decision.get("action")
            target = decision.get("target", "")
            if action == "install_package" and target in installed:
                decision["result"] = "ok"
            elif action == "escalate":
                decision["result"] = "escalated"
            else:
                decision["result"] = "skipped"
            decision["executed_at"] = _now()
            changed = True
        if changed:
            dump_decisions(self.decisions, self.out / "decision-log.jsonl")

    @staticmethod
    def _merge_decisions(old: list[dict], new: list[dict]) -> list[dict]:
        out: list[dict] = []
        seen: set[tuple] = set()
        for d in old + new:
            # 同一动作/目标只保留第一条（旧的已回填 result 优先）
            key = (d.get("action"), d.get("target"))
            if key in seen:
                continue
            seen.add(key)
            out.append(d)
        for idx, d in enumerate(out, 1):
            d["seq"] = idx
        return out

    def configure(self) -> None:
        """执行 CMake 配置；失败时按策略做受控修复或升级。"""
        t0 = time.monotonic()
        assert self.plan is not None
        paths = builder.BuildPaths(self.src, self.out / "build", self.out / "stage")
        paths.ensure(fresh=self.opt.fresh)
        cmake_args = list(self.plan.cmake_args)
        attempts = 0
        while True:
            attempts += 1
            result = builder.configure(
                paths, cmake_args, self.runner, timeout=self.opt.configure_timeout
            )
            if result.ok:
                self.mark(
                    "configure",
                    "ok",
                    duration_s=round(time.monotonic() - t0, 3),
                    exit_code=0,
                    log=result.log,
                    attempts=attempts,
                )
                return
            repaired = self._repair_configure(result, cmake_args)
            if repaired and attempts < self.opt.max_repairs:
                continue
            if attempts < self.opt.max_repairs:
                action, _ = self._diagnose_and_fix("configure", result, paths, 0)
                if action == "configure":
                    cmake_args[:] = list(self.plan.cmake_args) if self.plan else cmake_args
                    continue
            self.mark(
                "configure",
                "fail",
                duration_s=round(time.monotonic() - t0, 3),
                exit_code=result.exit_code,
                log=result.log,
                attempts=attempts,
                errors=builder.first_errors(result),
            )
            raise RuntimeError("configure 失败，见 %s" % result.log)

    def _repair_configure(self, result, cmake_args: list[str]) -> bool:
        if self.opt.no_rule_repair:
            return False
        if not self.opt.install_deps:
            return False
        text = result.tail or ""
        if "gcovr" in text.lower() and any("WITH_COVERAGE" in a for a in cmake_args):
            cmake_args[:] = [a for a in cmake_args if "WITH_COVERAGE" not in a]
            self._record_decision("set_cmake_option", "WITH_COVERAGE=OFF", "configure 缺少 gcovr", "关闭覆盖率构建")
            return True
        names: list[str] = []
        for pattern in MISSING_DEP_PATTERNS:
            names.extend(pattern.findall(text))
        packages: list[str] = []
        # YubiKey 内置 ykcore 的 libusb 检查不是 find_package，单独兜底
        if "libusb-1.0 dev package required" in text:
            packages.append("libusb-1.0-0-dev")
        for name in dict.fromkeys(names):
            entry = _kb_lookup(self.kb, name)
            if entry:
                packages.extend(entry.get("apt", []))
        packages = sorted(set(packages))
        if not packages:
            return False
        install = self._apt_install(packages, "logs/install-repair.log")
        self._record_decision(
            "install_package",
            " ".join(packages),
            "configure 报缺少依赖: %s" % "、".join(dict.fromkeys(names)),
            "安装后重新 configure",
            result="ok" if install.ok else "fail",
        )
        return install.ok

    def build(self) -> None:
        """执行编译；OOM 时降并发重试，并把尝试次数写入状态。"""
        t0 = time.monotonic()
        paths = builder.BuildPaths(self.src, self.out / "build", self.out / "stage")
        jobs = max(1, self.opt.jobs)
        attempts = 0
        while True:
            attempts += 1
            result = builder.build(paths, self.runner, jobs=jobs, timeout=self.opt.build_timeout)
            if result.ok:
                self.mark(
                    "build",
                    "ok",
                    duration_s=round(time.monotonic() - t0, 3),
                    exit_code=0,
                    log=result.log,
                    jobs=jobs,
                    attempts=attempts,
                )
                return
            if builder.is_oom(result) and jobs > 1:
                self._record_decision(
                    "lower_parallelism",
                    "jobs=%d" % (jobs - 1),
                    "构建日志出现 OOM 特征",
                    "降低并发后重试",
                    result="ok",
                )
                jobs -= 1
                attempts -= 1  # OOM 降并发不计入修复轮次
                continue
            packages = [] if self.opt.no_rule_repair else _diagnose_build_packages(result.tail or "")
            if packages and not self.opt.install_deps:
                packages = []
            if packages and attempts < self.opt.max_repairs:
                install = self._apt_install(packages, "logs/install-repair-build.log")
                self._record_decision(
                    "install_package",
                    " ".join(packages),
                    "构建日志命中缺失头文件/库映射",
                    "安装后重新 configure + build",
                    result="ok" if install.ok else "fail",
                )
                if install.ok:
                    cfg = builder.configure(
                        paths,
                        self.plan.cmake_args if self.plan else [],
                        self.runner,
                        timeout=self.opt.configure_timeout,
                    )
                    if not cfg.ok:
                        break
                    continue
            if attempts < self.opt.max_repairs:
                action, new_jobs = self._diagnose_and_fix("build", result, paths, jobs)
                if action == "build":
                    jobs = max(1, new_jobs)
                    continue
                if action == "configure":
                    cfg = builder.configure(
                        paths,
                        self.plan.cmake_args if self.plan else [],
                        self.runner,
                        timeout=self.opt.configure_timeout,
                    )
                    if cfg.ok:
                        continue
                    break
            self.mark(
                "build",
                "fail",
                duration_s=round(time.monotonic() - t0, 3),
                exit_code=result.exit_code,
                log=result.log,
                attempts=attempts,
                oom=builder.is_oom(result),
                errors=builder.first_errors(result),
            )
            raise RuntimeError("build 失败，见 %s" % result.log)

    def install_stage(self) -> None:
        """把构建产物安装到暂存树（DESTDIR），不改动宿主系统。"""
        t0 = time.monotonic()
        paths = builder.BuildPaths(self.src, self.out / "build", self.out / "stage")
        paths.ensure(fresh=False)
        result = builder.install(paths, self.runner, timeout=self.opt.install_timeout)
        if not result.ok:
            self.mark("install-stage", "fail", duration_s=round(time.monotonic() - t0, 3), exit_code=result.exit_code, log=result.log)
            raise RuntimeError("安装到暂存目录失败，见 %s" % result.log)
        self.mark("install-stage", "ok", duration_s=round(time.monotonic() - t0, 3), exit_code=0, log=result.log)

    def package(self) -> None:
        """由暂存树生成 .deb，控制字段与依赖由 dpkg 工具链计算。"""
        t0 = time.monotonic()
        stage = self.out / "stage"
        package = detect_package_name(self.src)
        version = detect_version(self.src)
        main_binary = find_main_binary(stage, package)
        depends = []
        if main_binary:
            depends = shlibs_depends(stage, main_binary, package)
            if not depends:
                depends = ldd_depends(stage, main_binary)
        meta = DebMeta(
            package=package,
            version="%s-1kylin1" % version,
            architecture=detect_architecture(),
            summary="%s %s (built by adapt-agent)" % (package, version),
            description="Built from source on Kylin V10 SP1 by adapt-agent.",
            depends=depends or ["libc6"],
        )
        deb = self.out / "dist" / ("%s_%s_%s.deb" % (package, meta.version, meta.architecture))
        result = build_deb(stage, deb, meta, self.runner)
        if not result.ok:
            self.mark("package", "fail", duration_s=round(time.monotonic() - t0, 3), exit_code=result.exit_code, log=result.log)
            raise RuntimeError("打包失败，见 %s" % result.log)
        fields = deb_fields(deb)
        self.state["deb"] = {
            "path": str(deb),
            "sha256": _sha256(deb),
            "size": deb.stat().st_size,
            "fields": fields,
            "main_binary": main_binary,
        }
        self.save_state()
        self.mark(
            "package",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            exit_code=0,
            log=result.log,
            deb=str(deb),
        )

    def artifacts(self) -> None:
        """识别暂存树中的产物并分类落盘。"""
        t0 = time.monotonic()
        deb = self.state.get("deb", {}).get("path")
        report = collect_artifacts(self.out / "stage", deb)
        data = report.to_dict()
        data["main_binary"] = self.state.get("deb", {}).get("main_binary", "")
        (self.out / "artifacts.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.mark(
            "artifacts",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            total=report.summary.get("total", 0),
        )

    def software_profile(self) -> None:
        """生成软件画像：元数据、桌面入口、UI 静态结构、运行时依赖。"""
        t0 = time.monotonic()
        assert self.plan is not None
        artifacts = json.loads((self.out / "artifacts.json").read_text(encoding="utf-8"))
        profile = build_software_profile(
            self.src,
            self.out / "stage",
            artifacts,
            self.plan.to_dict(),
            env=self.env or {},
            binary_version=self.state.get("binary_version", ""),
        )
        dump_profile(profile, self.out / "software-profile.json")
        self.mark(
            "software-profile",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            completeness=profile.get("completeness", {}).get("score", 0),
        )

    def verify(self, preserve_install: bool = False) -> None:
        """安装冒烟：dpkg -i、版本输出、desktop 校验与依赖闭包。"""
        t0 = time.monotonic()
        if not self.opt.verify:
            self.mark("verify", "skipped", reason="--no-verify")
            return
        previous: dict = {}
        previous_path = self.out / "verify.json"
        if preserve_install and previous_path.exists():
            try:
                previous = json.loads(previous_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                previous = {}
        deb = self.state.get("deb", {}).get("path", "")
        artifacts = json.loads((self.out / "artifacts.json").read_text(encoding="utf-8"))
        main = self.state.get("deb", {}).get("main_binary") or ""
        main_path = self.out / "stage" / main if main else None
        result = {
            "deb_readable": bool(deb and Path(deb).exists()),
            "deb_fields": deb_fields(Path(deb)) if deb and Path(deb).exists() else {},
            "install_ok": previous.get("install_ok", False) if preserve_install else False,
            "install_skipped": previous.get("install_skipped", True) if preserve_install else not self.opt.install_deb,
            "install_log": previous.get("install_log", "") if preserve_install else "",
            "version_output": "",
            "desktop_ok": False,
            "desktop_skipped": True,
            "desktop_log": "",
            "ldd_missing": ldd_missing(main_path) if main_path else [],
        }
        # desktop 校验
        desktop_files = [i for i in artifacts.get("items", []) if i.get("kind") == "desktop"]
        if desktop_files and which("desktop-file-validate"):
            desktop_path = self.out / "stage" / desktop_files[0]["path"]
            code, out, err = _run_capture(["desktop-file-validate", str(desktop_path)])
            result["desktop_skipped"] = False
            result["desktop_ok"] = code == 0
            result["desktop_log"] = (out + err).strip()
        # 安装冒烟
        if self.opt.install_deb and deb and not preserve_install:
            install = self.runner.run(
                ["sudo", "-n", "dpkg", "-i", deb], "logs/install-deb.log", timeout=300
            )
            result["install_ok"] = install.ok
            result["install_skipped"] = False
            result["install_log"] = install.log
        # 启动版本（暂存树里的二进制；GUI 版可能被 FDO/DBus 初始化卡住，
        # 失败时回退到同目录的 keepassxc-cli，保证仍有"可执行"证据）
        if main_path and main_path.exists():
            version, version_error = _detect_binary_version(main_path)
            if version:
                result["version_output"] = version
                self.state["binary_version"] = version
                self.save_state()
            else:
                result["version_error"] = version_error
        (self.out / "verify.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.mark(
            "verify",
            "ok" if result["deb_readable"] and not result["ldd_missing"] else "warn",
            duration_s=round(time.monotonic() - t0, 3),
            install_ok=result["install_ok"],
            desktop_ok=result["desktop_ok"],
        )

    def report(self) -> None:
        """生成 8 章适配报告，并把指标写入 state。"""
        t0 = time.monotonic()
        self._finalize_decisions()
        phases = self.state.get("phases", {})
        metrics = {
            "total_duration_s": round(
                sum(p.get("duration_s", 0) or 0 for p in phases.values()), 3
            ),
            "phases": {k: v.get("duration_s", 0) for k, v in phases.items()},
            "jobs": self.opt.jobs,
            "feature_mode": self.opt.feature_mode,
        }
        (self.out / "metrics.json").write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        write_adapt_report(self.out)
        self.mark("report", "ok", duration_s=round(time.monotonic() - t0, 3))

    def _record_decision(
        self,
        action: str,
        target: str,
        rationale: str,
        expected: str,
        result: str = "pending",
        phase: str = "repair",
        evidence: str = "logs/configure.log 或 logs/build.log",
    ) -> None:
        self.decisions.append(
            {
                "seq": len(self.decisions) + 1,
                "ts": _now(),
                "phase": phase,
                "action": action,
                "target": target,
                "evidence": evidence,
                "rationale": rationale,
                "expected": expected,
                "result": result,
            }
        )
        dump_decisions(self.decisions, self.out / "decision-log.jsonl")

    # ---------- main ----------
    def run(self) -> int:
        """按阶段顺序执行；输入指纹一致且产物存在时跳过已完成阶段。"""
        self.state["options"] = {
            "feature_mode": self.opt.feature_mode,
            "jobs": self.opt.jobs,
            "install_deps": self.opt.install_deps,
            "dry_run": self.opt.dry_run,
            "fresh": self.opt.fresh,
            "install_deb": self.opt.install_deb,
            "manifest": self.opt.manifest or "",
        }
        self.save_state()
        steps = [
            ("preflight", self.preflight),
            ("analyze", self.analyze),
            ("plan", self.plan_build),
            ("install", self.install_deps),
            ("configure", self.configure),
            ("build", self.build),
            ("install-stage", self.install_stage),
            ("package", self.package),
            ("artifacts", self.artifacts),
            ("software-profile", self.software_profile),
            ("verify", self.verify),
            ("report", self.report),
        ]
        if self.opt.dry_run:
            steps = [s for s in steps if s[0] in {"preflight", "analyze", "plan", "report"}]
        for name, func in steps:
            if self._can_resume(name):
                print("==> resume skip: %s" % name)
                self._record_resume(name)
                continue
            try:
                func()
            except Exception as exc:  # noqa: BLE001 - 顶层需要落盘失败
                self.state.setdefault("errors", []).append({"phase": name, "error": str(exc), "ts": _now()})
                self.state["status"] = "fail"
                self.state["failed_phase"] = name
                self.state["finished_at"] = _now()
                self.save_state()
                try:
                    self.report()
                except Exception as report_exc:  # noqa: BLE001 - 报告失败不掩盖原始错误
                    print("警告：失败报告生成失败：%s" % report_exc, file=sys.stderr)
                print("阶段失败 [%s]: %s" % (name, exc))
                return 1
        self.state["finished_at"] = _now()
        self.state["status"] = "ok"
        self.save_state()
        return 0


def _kb_lookup(kb: dict, name: str) -> dict | None:
    for entry in kb.get("mappings", []):
        if entry.get("find_package", "").lower() == name.lower():
            return entry
    return None


def _diagnose_build_packages(text: str) -> list[str]:
    packages: set[str] = set()
    for header, pkg in HEADER_PACKAGES.items():
        if header in text:
            packages.add(pkg)
    for match in re.findall(r"cannot find -l([A-Za-z0-9_.+-]+)", text):
        if match in LIB_PACKAGES:
            packages.add(LIB_PACKAGES[match])
    for match in re.findall(r"fatal error:\s*([^:\s]+\.h)", text):
        for key, pkg in HEADER_PACKAGES.items():
            if match.endswith(key.lstrip("/")) or key.strip("/") in match:
                packages.add(pkg)
    return sorted(packages)


def _os_release() -> str:
    try:
        text = Path("/etc/os-release").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'PRETTY_NAME="?([^"\n]+)"?', text)
        return m.group(1) if m else ""
    except OSError:
        return ""


def _run_capture(cmd: list[str], timeout: int = 30, env: dict | None = None) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=env,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        # 超时也要把已经输出到 stdout/stderr 的内容带回来（GUI 版 --version 可能先打印再卡住）
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", errors="replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", errors="replace")
        return 124, out, err or "timeout"
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _detect_binary_version(main_path: Path) -> tuple[str, str]:
    """优先 GUI 版 --version；被 FDO/DBus 初始化卡住时回退 keepassxc-cli。"""
    cli_path = main_path.parent / "keepassxc-cli"
    candidates = [main_path, cli_path]
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent",
        "XDG_RUNTIME_DIR": os.environ.get("XDG_RUNTIME_DIR", "/tmp"),
    }
    errors: list[str] = []
    for exe in candidates:
        if not exe.exists():
            continue
        code, out, err = _run_capture([str(exe), "--version"], timeout=10, env=env)
        text = (out or "").strip()
        if text:
            first = text.splitlines()[0].strip()
            if first:
                return first, ""
        errors.append("%s exit=%s %s" % (exe.name, code, (err or "").strip()[:160]))
    return "", "；".join(errors)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_adapt(options: AdaptOptions) -> int:
    """命令行入口：按 `--engine` 选择编排路径。"""
    if getattr(options, "engine", "legacy") == "next":
        from .backends.legacy import run_with_engine

        return run_with_engine(options)
    return AdaptPipeline(options).run()


def run_verify_only(out: str | Path, install_deb: bool = False) -> int:
    """对已有 out 重跑验证与报告，不重新编译、不重新打包。"""
    out_path = Path(out).resolve()
    state_path = out_path / "state.json"
    if not state_path.exists():
        print("找不到 %s；这不是一次完整的 adapt 输出目录" % state_path, file=sys.stderr)
        return 2
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("state.json 解析失败: %s" % exc, file=sys.stderr)
        return 2
    options = AdaptOptions(
        src=state.get("src", ""),
        out=str(out_path),
        feature_mode=(state.get("options") or {}).get("feature_mode", "auto"),
        jobs=(state.get("options") or {}).get("jobs", 2),
        install_deb=install_deb,
        verify=True,
    )
    pipeline = AdaptPipeline(options)
    pipeline.state = state
    try:
        pipeline.verify(preserve_install=not install_deb)
        pipeline.report()
    except Exception as exc:  # noqa: BLE001 - 命令行需要输出失败原因
        print("重跑验证失败: %s" % exc, file=sys.stderr)
        return 1
    print("验证结果: %s" % (out_path / "verify.json"))
    print("报告: %s" % (out_path / "report.md"))
    return 0
