"""源码与构建系统检测。

detector 层只回答三个问题：
1. 源码目录是否可用；
2. 由哪个构建系统适配器接管；
3. 当前环境是否具备它的工具链。
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from ..buildsystems import BuildAdapter, detect_build_system, supported_text
from .. import verify_env
from ..env_manifest import load_manifest, validate_manifest
from ..runner import which
from ..sysinfo import arch, disk_free_gb, disk_total_gb, kernel, mem_total_gb, os_release_text, swap_total_gb
from ..verify_env import verify

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def check_manifest_gate(pipe: "AdaptPipeline") -> None:
    """bootstrap 门禁：没有通过校验的 env-manifest 就不允许构建。"""
    candidates = []
    if pipe.opt.manifest:
        candidates.append(Path(pipe.opt.manifest))
    candidates += [pipe.out.parent / "bootstrap" / "env-manifest.json", pipe.out / "env-manifest.json"]
    manifest_path = next((path for path in candidates if path.exists()), None)
    if pipe.opt.manifest and not Path(pipe.opt.manifest).exists():
        raise RuntimeError("指定的 env-manifest 不存在: %s" % pipe.opt.manifest)
    if manifest_path is None:
        raise RuntimeError(
            "缺少 env-manifest，拒绝构建。先运行：\n"
            "  bash run.sh bootstrap --src %s --out %s"
            % (pipe.src, pipe.out.parent / "bootstrap")
        )

    manifest = load_manifest(manifest_path)
    pipe.manifest_data = manifest
    problems = validate_manifest(manifest)
    if problems:
        raise RuntimeError("env-manifest 校验失败：%s" % "；".join(problems))
    expected_root = (manifest.get("source") or {}).get("root", "")
    if expected_root and Path(expected_root).resolve() != pipe.src:
        raise RuntimeError(
            "env-manifest 对应源码 %s，与当前 %s 不一致；请重跑 bootstrap"
            % (expected_root, pipe.src)
        )

    bootstrap_path = manifest_path.parent / "bootstrap.json"
    if bootstrap_path.exists():
        try:
            bootstrap = json.loads(bootstrap_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            bootstrap = {}
        if bootstrap and not bootstrap.get("ready", False):
            raise RuntimeError("bootstrap 未通过（%s）；先修复环境再构建" % bootstrap_path)

    mode = "full" if pipe.opt.feature_mode in {"full", "auto"} else "minimal"
    result = verify_env.verify(manifest, mode, src=pipe.src)
    (pipe.out / "verify-env.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pipe.state["manifest"] = {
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


@dataclass
class Detection:
    adapter: BuildAdapter | None
    build_system: str = ""
    files: list[str] = field(default_factory=list)

    @property
    def supported(self) -> bool:
        return self.adapter is not None


@dataclass
class PreflightReport:
    detection: Detection
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    environment: dict = field(default_factory=dict)


def detect_source(src: Path) -> Detection:
    adapter = detect_build_system(src)
    if adapter is None:
        return Detection(adapter=None)
    return Detection(adapter=adapter, build_system=adapter.name)


def _os_release() -> str:
    return os_release_text()


def _mem_total() -> str:
    value = mem_total_gb()
    return "%.1f GB" % value if value else ""


def _disk_free(path: Path) -> str:
    free = disk_free_gb(path)
    total = disk_total_gb(path)
    return "%.1f GB free / %.1f GB" % (free, total) if total else ""


def environment_snapshot(out: Path) -> dict:
    """保持与 v0.3 相同的字段与顺序，避免 state 漂移。"""
    return {
        "os_release": _os_release(),
        "kernel": kernel(),
        "arch": arch(),
        "mem_total": _mem_total(),
        "disk": _disk_free(out),
        "tools": {
            t: which(t) or ""
            for t in (
                "cmake",
                "ninja",
                "gcc",
                "g++",
                "pkg-config",
                "dpkg-deb",
                "dpkg-shlibdeps",
            )
        },
    }


def inspect_source(src: Path, out: Path) -> PreflightReport:
    """启动前检查；不读写 pipeline 状态。"""
    detection = detect_source(src)
    problems: list[str] = []
    warnings: list[str] = []

    if not src.is_dir():
        problems.append("源码目录不存在: %s" % src)
        required = {"gcc", "g++", "pkg-config"}
    elif detection.adapter is None:
        problems.append(
            "源码目录缺少受支持的构建系统（当前支持 %s）: %s"
            % (supported_text(), src)
        )
        required = {"gcc", "g++", "pkg-config"}
    else:
        required = set(detection.adapter.required_tools()) | {"gcc", "g++", "pkg-config"}

    for tool in sorted(required):
        if which(tool) is None:
            problems.append("缺少工具: %s" % tool)
    if which("dpkg-deb") is None:
        problems.append("缺少 dpkg-deb（无法打包）")

    free = shutil.disk_usage(out).free if out.exists() else 0
    if free and free < 2 * 1024**3:
        problems.append("输出目录可用空间不足 2 GB")

    return PreflightReport(
        detection=detection,
        problems=problems,
        warnings=warnings,
        environment=environment_snapshot(out),
    )
