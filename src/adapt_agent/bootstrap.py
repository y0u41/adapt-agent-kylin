"""bootstrap：把"环境准备"从构建流水线里独立出来，先验收环境，再允许 adapt。

解决的问题（12-08 复盘）：
- 新快照缺目录/源码/工具，adapt 跑到一半才报错；
- sudo 未配免密，装依赖时中断；
- libusb / Qt 私有头等隐藏依赖，编译到一半才暴露；
- 旧 bundle、旧计划混用。

bootstrap 的产物：
    env-manifest.json   源码需要什么（包/头文件/命令）
    verify-env.json     当前机器是否满足
    bootstrap.json      门禁结论（ready=true/false）
    env-report.md       人读报告
    state.json          阶段状态

只有 `ready=true` 时，`adapt` 才会启动。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import env_manifest
from .decision_log import DecisionLog
from .env_manifest import build_manifest, dump_manifest, profile_packages, sha256_file
from .runner import CommandRunner, which
from .timeutil import now_iso as _now
from .verify_env import check_swap, installed_packages, verify


def _kysec_note(src: str | Path) -> str:
    """Autotools 的 libtool 会被 KYSEC 执行控制拦截，提前给出可操作的告警。"""
    from .detector import detect_source

    detection = detect_source(Path(src))
    if detection.build_system not in {"autotools"}:
        return ""
    if which("getstatus") is None:
        return ""
    code, out, err = _run(["getstatus"], timeout=10)
    text = out + err
    if "KySec status: enabled" in text and "softmode" not in text.lower():
        return (
            "KYSEC 执行控制已开启：Autotools（libtool）可能报 "
            "“KYSEC: 权限不够”；构建前可执行 sudo setstatus softmode"
        )
    return ""


def _run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _os_pretty() -> str:
    text = _read("/etc/kylin-release") or _read("/etc/os-release")
    match = re.search(r'PRETTY_NAME="?([^"\n]+)', text)
    if match:
        return match.group(1).strip()
    return text.strip().splitlines()[0] if text.strip() else "unknown"


def _mem_total_gb() -> float:
    text = _read("/proc/meminfo")
    match = re.search(r"MemTotal:\s+(\d+)\s+kB", text)
    return round(int(match.group(1)) / 1024 / 1024, 1) if match else 0.0


def _disk_free_gb(path: str | Path) -> float:
    try:
        return round(shutil.disk_usage(str(path)).free / 1024 ** 3, 1)
    except OSError:
        return 0.0


def _tree_sha256(root: Path) -> str:
    from .pipeline import hash_tree

    return hash_tree(root)


def _ensure_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        return True
    except OSError:
        if sys.platform != "linux" or shutil.which("sudo") is None:
            return False
        code, _, _ = _run(["sudo", "-n", "mkdir", "-p", str(path)])
        if code != 0:
            return False
        if hasattr(os, "getuid"):
            _run(["sudo", "-n", "chown", "-R", "%d:%d" % (os.getuid(), os.getgid()), str(path)])
        try:
            path.mkdir(parents=True, exist_ok=True)
            return True
        except OSError:
            return False


@dataclass
class BootstrapOptions:
    src: str
    out: str
    profile: str = "full"
    install: bool = True
    check_only: bool = False
    ensure_swap: bool = True
    min_swap_gb: int = 4
    archive: str | None = None
    bundle: str | None = None
    extra_packages: list[str] = field(default_factory=list)


class Bootstrap:
    def __init__(self, options: BootstrapOptions) -> None:
        if options.profile not in {"minimal", "full"}:
            raise ValueError("bootstrap profile 必须是 minimal/full")
        self.opt = options
        self.src = Path(options.src).resolve()
        self.out = Path(options.out).resolve()
        if not _ensure_dir(self.out / "logs"):
            raise RuntimeError("无法创建输出目录: %s" % self.out)
        self.runner = CommandRunner(
            self.out, events_path=self.out / "events.jsonl", default_timeout=1800
        )
        self.state: dict = {
            "schema_version": 1,
            "src": str(self.src),
            "out": str(self.out),
            "started_at": _now(),
            "phases": {},
        }
        self.log = DecisionLog(self.out)
        self.manifest: dict = {}
        self.verification: dict = {}
        self.failures: list[str] = []
        self.warnings: list[str] = []
        self.system: dict = {}

    # ---------- state ----------
    def _save(self) -> None:
        self.state["updated_at"] = _now()
        (self.out / "state.json").write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _phase(self, name: str, status: str, **extra) -> None:
        info = self.state.setdefault("phases", {}).setdefault(name, {})
        info["status"] = status
        info["updated_at"] = _now()
        info.update({k: v for k, v in extra.items() if v is not None})
        self._save()

    # ---------- checks ----------
    def probe_system(self) -> None:
        t0 = time.monotonic()
        self.system = {
            "platform": sys.platform,
            "os_release": _os_pretty(),
            "kernel": _read("/proc/sys/kernel/osrelease").strip() or "unsupported",
            "arch": os.uname().machine if hasattr(os, "uname") else sys.platform,
            "cpu_count": os.cpu_count() or 0,
            "mem_total_gb": _mem_total_gb(),
            "disk_root_free_gb": _disk_free_gb("/"),
            "disk_out_free_gb": _disk_free_gb(self.out),
            "swap": check_swap(self.opt.min_swap_gb),
        }
        notes: list[str] = []
        if self.system["platform"] != "linux":
            self.failures.append("当前不是 Linux（%s），无法进行复赛构建" % sys.platform)
        if self.system["mem_total_gb"] and self.system["mem_total_gb"] < 3.0:
            notes.append("内存 %.1f GB，低于建议的 3.8 GB" % self.system["mem_total_gb"])
        if self.system["disk_out_free_gb"] and self.system["disk_out_free_gb"] < 8.0:
            notes.append("输出目录可用 %.1f GB，低于建议的 8 GB" % self.system["disk_out_free_gb"])
        if not self.system["swap"]["ok"]:
            notes.append("swap 不足 %s GB" % self.opt.min_swap_gb)
        kysec = _kysec_note(self.opt.src)
        if kysec:
            notes.append(kysec)
        self.warnings.extend(notes)
        self.state["system"] = self.system
        self._phase("system", "ok" if not self.failures else "fail", duration_s=round(time.monotonic() - t0, 3), warnings=notes)

    def make_manifest(self) -> None:
        t0 = time.monotonic()
        self.manifest = build_manifest(
            self.src,
            extra_packages=self.opt.extra_packages,
            archive=self.opt.archive,
        )
        manifest_path = dump_manifest(self.manifest, self.out / "env-manifest.json")
        self.state["manifest"] = {
            "path": str(manifest_path),
            "hash": self.manifest.get("manifest_hash", ""),
            "tool_version": self.manifest.get("tool_version", ""),
            "profile": self.opt.profile,
        }
        self._phase("manifest", "ok", duration_s=round(time.monotonic() - t0, 3))

    def ensure_swap(self) -> None:
        t0 = time.monotonic()
        current = check_swap(self.opt.min_swap_gb)
        if current["ok"]:
            self._phase("swap", "ok", duration_s=round(time.monotonic() - t0, 3), swap=current)
            return
        if self.opt.check_only or not self.opt.ensure_swap:
            msg = "swap 不足 %s GB（当前 %s GB），且未启用自动创建" % (
                self.opt.min_swap_gb,
                current["total_gb"],
            )
            self.failures.append(msg)
            self._phase("swap", "fail", duration_s=round(time.monotonic() - t0, 3), swap=current, reason=msg)
            return
        if not self._sudo_ok():
            msg = "swap 不足且 sudo 未配置免密，无法自动创建"
            self.failures.append(msg)
            self._phase("swap", "fail", duration_s=round(time.monotonic() - t0, 3), swap=current, reason=msg)
            return
        path = Path("/data/swapfile") if Path("/data").is_dir() else Path("/swapfile")
        size = "%dG" % self.opt.min_swap_gb
        self.runner.run(["sudo", "-n", "swapoff", str(path)], "logs/swapoff.log")
        result = self.runner.run(
            ["sudo", "-n", "fallocate", "-l", size, str(path)], "logs/swap-fallocate.log"
        )
        if not result.ok:
            result = self.runner.run(
                ["sudo", "-n", "dd", "if=/dev/zero", "of=%s" % path, "bs=1M", "count=%d" % (self.opt.min_swap_gb * 1024), "status=none"],
                "logs/swap-dd.log",
            )
        steps = [
            ["sudo", "-n", "chmod", "600", str(path)],
            ["sudo", "-n", "mkswap", str(path)],
            ["sudo", "-n", "swapon", str(path)],
        ]
        ok = result.ok
        for step in steps:
            step_result = self.runner.run(step, "logs/swap-%s.log" % step[2])
            ok = ok and step_result.ok
        if ok:
            fstab = Path("/etc/fstab")
            try:
                text = fstab.read_text(encoding="utf-8", errors="replace")
                if str(path) not in text:
                    with fstab.open("a", encoding="utf-8") as fh:
                        fh.write("\n%s none swap sw 0 0\n" % path)
            except OSError as exc:
                self.warnings.append("swap 已启用，但写入 /etc/fstab 失败：%s" % exc)
        after = check_swap(self.opt.min_swap_gb)
        self.log.add(
            "create_swap",
            str(path),
            "swap 不足 %s GB，3.8 GB 内存下大项目有 OOM 风险" % self.opt.min_swap_gb,
            "swap 达到下限后允许 adapt 进入编译",
            result="ok" if after["ok"] else "fail",
            phase="bootstrap",
            evidence="bootstrap.json#system.swap",
        )
        if not after["ok"]:
            self.failures.append("创建 swap 失败（%s）" % path)
        self._phase(
            "swap",
            "ok" if after["ok"] else "fail",
            duration_s=round(time.monotonic() - t0, 3),
            swap=after,
            path=str(path),
        )

    def _sudo_ok(self) -> bool:
        # 先清掉当前 tty 的 sudo 时间戳，避免"刚才输过密码"被误判成 NOPASSWD。
        _run(["sudo", "-k"])
        code, _, _ = _run(["sudo", "-n", "true"], timeout=10)
        return code == 0

    def install_packages(self) -> None:
        t0 = time.monotonic()
        packages = profile_packages(self.manifest, self.opt.profile)
        skip_reason = ""
        if self.opt.check_only:
            skip_reason = "--check-only"
        elif not self.opt.install:
            skip_reason = "--no-install"
        elif self.failures:
            skip_reason = "前置检查失败"
        if skip_reason:
            self._phase("install", "skipped", reason=skip_reason)
            self.log.add(
                "skip_install",
                "apt",
                "bootstrap 未执行安装：%s" % skip_reason,
                "本轮不改变系统包",
                result="skipped",
                phase="bootstrap",
                evidence="env-manifest.json#profiles.%s.apt" % self.opt.profile,
            )
            return
        installed = installed_packages()
        missing = [p for p in packages if p not in installed]
        if not missing:
            self._phase(
                "install", "ok", duration_s=round(time.monotonic() - t0, 3), packages=[], reason="依赖均已安装"
            )
            self.log.add(
                "skip_install",
                "apt",
                "manifest 中的 %d 个包均已安装" % len(packages),
                "无需改动系统，直接进入构建",
                result="skipped",
                phase="bootstrap",
                evidence="env-manifest.json#profiles.%s.apt + dpkg-query" % self.opt.profile,
            )
            return
        if which("sudo") is None:
            self.failures.append("缺少 sudo，无法安装依赖：%s" % " ".join(missing))
            self._phase("install", "fail", reason="缺少 sudo")
            return
        if not self._sudo_ok():
            self.failures.append(
                "sudo 未配置免密（sudo -n 失败）；请先配置 NOPASSWD 再运行 bootstrap"
            )
            self._phase("install", "fail", reason="sudo 未配置免密")
            return
        result = self.runner.run(
            ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", *missing],
            "logs/apt-install.log",
        )
        if not result.ok and "Unable to locate package" in (result.tail or ""):
            self.runner.run(["sudo", "-n", "apt-get", "update"], "logs/apt-update.log")
            result = self.runner.run(
                ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", *missing],
                "logs/apt-install.log",
            )
        for pkg in missing:
            self.log.add(
                "install_package",
                pkg,
                "env-manifest 声明 %s 为构建所需，当前环境缺失" % self.opt.profile,
                "安装后头文件与命令检查通过",
                result="ok" if result.ok else "fail",
                phase="bootstrap",
                evidence="env-manifest.json#profiles.%s.apt + logs/apt-install.log" % self.opt.profile,
            )
        if not result.ok:
            tail = [line for line in (result.tail or "").splitlines() if line.strip()][-8:]
            self.failures.append("依赖安装失败（%s）：%s" % (result.log, "；".join(tail) or "无输出"))
            self._phase("install", "fail", duration_s=round(time.monotonic() - t0, 3), log=result.log)
            return
        self._phase(
            "install",
            "ok",
            duration_s=round(time.monotonic() - t0, 3),
            log=result.log,
            packages=missing,
        )

    def run_verify(self) -> None:
        t0 = time.monotonic()
        self.verification = verify(self.manifest, self.opt.profile, src=self.src)
        (self.out / "verify-env.json").write_text(
            json.dumps(self.verification, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if not self.verification.get("ok"):
            for failure in self.verification.get("failures", []):
                if failure not in self.failures:
                    self.failures.append(failure)
        self._phase(
            "verify",
            "ok" if self.verification.get("ok") else "fail",
            duration_s=round(time.monotonic() - t0, 3),
        )

    def record_source(self) -> None:
        t0 = time.monotonic()
        info: dict[str, object] = {"root": str(self.src)}
        try:
            info["source_sha256"] = _tree_sha256(self.src) if self.src.is_dir() else ""
        except OSError as exc:
            info["source_sha256"] = ""
            self.warnings.append("源码哈希失败：%s" % exc)
        if self.opt.archive:
            archive = Path(self.opt.archive).resolve()
            info["archive"] = {
                "path": str(archive),
                "sha256": sha256_file(archive) if archive.exists() else "",
                "exists": archive.exists(),
            }
        if self.opt.bundle:
            bundle = Path(self.opt.bundle).resolve()
            info["bundle"] = {
                "path": str(bundle),
                "sha256": sha256_file(bundle) if bundle.exists() else "",
                "exists": bundle.exists(),
            }
        self.state["source"] = info
        self._phase("source", "ok", duration_s=round(time.monotonic() - t0, 3))

    # ---------- output ----------
    def write_outputs(self) -> None:
        ready = not self.failures
        bootstrap = {
            "schema_version": 1,
            "tool_version": env_manifest._tool_version(),
            "finished_at": _now(),
            "ready": ready,
            "status": "ok" if ready else "fail",
            "profile": self.opt.profile,
            "manifest": {
                "path": str(self.out / "env-manifest.json"),
                "hash": self.manifest.get("manifest_hash", ""),
                "tool_version": self.manifest.get("tool_version", ""),
            },
            "system": self.system,
            "failures": self.failures,
            "warnings": self.warnings,
            "install_performed": not self.opt.check_only and self.opt.install,
            "check_only": self.opt.check_only,
        }
        (self.out / "bootstrap.json").write_text(
            json.dumps(bootstrap, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (self.out / "env-report.md").write_text(self._render_report(bootstrap), encoding="utf-8")
        self.state["status"] = "ok" if ready else "fail"
        self.state["bootstrap"] = bootstrap
        self.state["finished_at"] = _now()
        if not ready:
            from .escalate import write_escalate

            try:
                write_escalate(
                    self.out,
                    "bootstrap",
                    "环境未就绪：" + "；".join(self.failures[:3]),
                    next_steps=[
                        "按 bootstrap.json 的 failures 逐条处理（缺包/头文件/命令/swap）",
                        "Autotools 项目若报 KYSEC 权限，执行 sudo setstatus softmode",
                        "确认 sudo -n true 可用（安装依赖需要免密）",
                    ],
                )
                self.state["escalate"] = "escalate.json"
            except Exception as exc:  # noqa: BLE001 - 交接失败不掩盖原始结论
                print("警告：escalate.json 生成失败：%s" % exc, file=sys.stderr)
        self._save()

    def _render_report(self, bootstrap: dict) -> str:
        checks = self.verification.get("checks", {})
        lines = [
            "# 环境准备报告（bootstrap）\n",
            "> 生成时间 %s；结论 **%s**。\n" % (_now(), "通过" if bootstrap["ready"] else "未通过"),
            "## 1. 系统\n",
            "| 项 | 值 |",
            "|---|---|",
            "| OS | %s |" % bootstrap["system"].get("os_release", ""),
            "| 内核 | %s |" % bootstrap["system"].get("kernel", ""),
            "| 架构 | %s |" % bootstrap["system"].get("arch", ""),
            "| CPU | %s 核 |" % bootstrap["system"].get("cpu_count", ""),
            "| 内存 | %s GB |" % bootstrap["system"].get("mem_total_gb", ""),
            "| swap | %s GB |" % (bootstrap["system"].get("swap") or {}).get("total_gb", ""),
            "| 输出目录可用 | %s GB |" % bootstrap["system"].get("disk_out_free_gb", ""),
            "",
            "## 2. 源码审计\n",
            "| 项 | 值 |",
            "|---|---|",
            "| 构建系统 | %s |" % (self.manifest.get("source") or {}).get("build_system", ""),
            "| find_package 声明 | %d |" % len((self.manifest.get("audit") or {}).get("find_packages", [])),
            "| 外部头文件命中 | %d |" % len((self.manifest.get("audit") or {}).get("includes", [])),
            "| 隐藏依赖 | %s |"
            % (
                ", ".join(
                    i["package"]
                    for i in (self.manifest.get("audit") or {}).get("hidden_packages", [])
                )
                or "无"
            ),
            "| manifest_hash | `%s` |" % self.manifest.get("manifest_hash", ""),
            "",
            "## 3. 校验\n",
            "| 检查 | 结果 | 说明 |",
            "|---|---|---|",
            "| 软件包 | %s | %s |" % (
                "PASS" if checks.get("packages", {}).get("ok") else ("SKIP" if checks.get("packages", {}).get("skipped") else "FAIL"),
                "缺少: " + " ".join(checks.get("packages", {}).get("missing", [])) if checks.get("packages", {}).get("missing") else "齐全",
            ),
            "| 头文件 | %s | %s |" % (
                "PASS" if checks.get("headers", {}).get("ok") else ("SKIP" if checks.get("headers", {}).get("skipped") else "FAIL"),
                "缺少: " + "；".join(checks.get("headers", {}).get("missing", [])) if checks.get("headers", {}).get("missing") else "齐全",
            ),
            "| 命令 | %s | %s |" % (
                "PASS" if checks.get("commands", {}).get("ok") else "FAIL",
                "缺少: " + " ".join(checks.get("commands", {}).get("missing", [])) if checks.get("commands", {}).get("missing") else "齐全",
            ),
            "| 源码 | %s | %s |" % (
                "PASS" if checks.get("source", {}).get("ok") else "FAIL",
                "；".join(checks.get("source", {}).get("problems", [])) or "就绪",
            ),
            "",
        ]
        if self.failures:
            lines.append("## 4. 未通过项\n")
            for item in self.failures:
                lines.append("- %s" % item)
            lines.append("")
        if self.warnings:
            lines.append("## 5. 告警\n")
            for item in self.warnings:
                lines.append("- %s" % item)
            lines.append("")
        return "\n".join(lines)

    # ---------- main ----------
    def run(self) -> int:
        self._save()
        steps = [
            ("system", self.probe_system),
            ("manifest", self.make_manifest),
            ("swap", self.ensure_swap),
            ("install", self.install_packages),
            ("source", self.record_source),
            ("verify", self.run_verify),
        ]
        for name, func in steps:
            try:
                func()
            except Exception as exc:  # noqa: BLE001 - 顶层落盘失败原因
                self.failures.append("%s 阶段异常：%s" % (name, exc))
                self._phase(name, "fail", error=str(exc))
        try:
            self.write_outputs()
        except Exception as exc:  # pragma: no cover - 落盘失败只能返回码
            print("写 bootstrap 产物失败: %s" % exc, file=sys.stderr)
            return 1
        if self.failures:
            print("bootstrap 未通过：")
            for item in self.failures:
                print("  - %s" % item)
            return 1
        print("bootstrap 通过：%s" % (self.out / "bootstrap.json"))
        return 0


def run_bootstrap(options: BootstrapOptions) -> int:
    return Bootstrap(options).run()
