"""环境探测：把"这台机器现在有什么"变成结构化事实。

全部探测都是只读命令；在非 Linux 平台返回 unsupported，方便在 Windows 上开发和测试
（profiler/differ 不依赖平台，prober 才依赖）。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - 平台相关
        return 127, "", str(exc)


@dataclass
class EnvSnapshot:
    platform: str
    os_release: str
    kernel: str
    apt: dict = field(default_factory=dict)
    pkg_config: dict = field(default_factory=dict)
    toolchain: dict = field(default_factory=dict)
    session: str = ""
    resources: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _read_first(paths: list[str]) -> str:
    for item in paths:
        try:
            text = Path(item).read_text(encoding="utf-8", errors="replace").strip()
            if text:
                return text
        except OSError:
            continue
    return ""


def _probe_apt() -> tuple[dict, str | None]:
    if shutil.which("dpkg-query") is None:
        return {}, "dpkg-query 不可用（非 Debian 系或未安装 dpkg）"
    code, out, err = run(["dpkg-query", "-W", "-f=${Package}\t${Version}\n"])
    if code != 0:
        return {}, f"dpkg-query 失败: {err.strip()[:200]}"
    packages: dict[str, str] = {}
    for line in out.splitlines():
        if "\t" not in line:
            continue
        name, _, version = line.partition("\t")
        packages[name.strip()] = version.strip()
    return packages, None


def _probe_pkg_config() -> tuple[dict, str | None]:
    if shutil.which("pkg-config") is None:
        return {}, "pkg-config 不可用"
    code, out, _ = run(["pkg-config", "--list-all"])
    if code != 0:
        return {}, "pkg-config --list-all 失败"

    # 注意：--list-all 的行是「模块名 + 描述」，**不含版本号**。
    # v0.1 把描述的第一个词当版本（如 Qt5X11Extras -> "Qt5"），导致误报 version_low；
    # 版本必须用 --modversion 单独取。
    names = [line.split()[0] for line in out.splitlines() if line.split()]
    modules: dict[str, str] = {}
    for start in range(0, len(names), 40):
        chunk = names[start:start + 40]
        code, out2, _ = run(["pkg-config", "--modversion"] + chunk)
        versions = [v.strip() for v in out2.splitlines()]
        if code == 0 and len(versions) == len(chunk):
            for name, version in zip(chunk, versions):
                if version:
                    modules[name] = version
            continue
        # 批量失败时逐个取，取不到就跳过（不猜版本）
        for name in chunk:
            code1, out1, _ = run(["pkg-config", "--modversion", name])
            version = out1.strip()
            if code1 == 0 and version:
                modules[name] = version
    return modules, None


def _version_of(cmd: list[str], pattern: str | None = None) -> str | None:
    if shutil.which(cmd[0]) is None:
        return None
    code, out, err = run(cmd)
    text = (out or err).strip()
    if code != 0 and not text:
        return None
    if pattern:
        found = re.search(pattern, text, re.M)
        return found.group(1) if found else text.splitlines()[0] if text else None
    return text.splitlines()[0] if text else None


def _probe_toolchain() -> dict:
    return {
        "gcc": _version_of(["gcc", "-dumpfullversion"]),
        "cmake": _version_of(["cmake", "--version"], r"cmake version ([0-9.]+)"),
        "ninja": _version_of(["ninja", "--version"]),
        "make": _version_of(["make", "--version"], r"GNU Make ([0-9.]+)"),
        "qmake": _version_of(["qmake", "-v"], r"Using Qt version ([0-9.]+)"),
        "dpkg": _version_of(["dpkg", "--version"], r"version ([0-9.]+)"),
        "pip": None,
    }


def _probe_resources() -> dict:
    """内存 / 磁盘 / CPU：用于报告里的环境证据，也解释了为什么用 -j2。"""
    out: dict = {"cpu_count": os.cpu_count() or 0}
    try:
        meminfo = Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace")
        found = re.search(r"MemTotal:\s+(\d+)\s+kB", meminfo)
        if found:
            out["mem_total_gb"] = round(int(found.group(1)) / 1024 / 1024, 1)
    except OSError:
        pass
    for label, path in (("disk_root_free_gb", "/"), ("disk_data_free_gb", "/data")):
        try:
            usage = shutil.disk_usage(path)
            out[label] = round(usage.free / 1024 ** 3, 1)
        except OSError:
            continue
    return out


def probe() -> EnvSnapshot:
    if sys.platform != "linux":
        return EnvSnapshot(
            platform=sys.platform,
            os_release=_read_first(["/etc/os-release"]) or "unknown",
            kernel="unsupported",
            warnings=["当前不是 Linux，环境探测未执行（profiler/differ 仍可运行）"],
        )

    apt, apt_warn = _probe_apt()
    pc, pc_warn = _probe_pkg_config()
    warnings = [w for w in (apt_warn, pc_warn) if w]

    return EnvSnapshot(
        platform="linux",
        os_release=_read_first(["/etc/kylin-release", "/etc/os-release"]) or "unknown",
        kernel=_read_first(["/proc/sys/kernel/osrelease"]) or "unknown",
        apt=apt,
        pkg_config=pc,
        toolchain=_probe_toolchain(),
        session=os.environ.get("XDG_SESSION_TYPE") or "unknown",
        resources=_probe_resources(),
        warnings=warnings,
    )


def dump_env(snapshot: EnvSnapshot, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
