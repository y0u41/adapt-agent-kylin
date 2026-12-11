"""环境校验：读取 env-manifest，检查包、头文件、命令与源码是否就绪。

与 `bootstrap` 的分工：
- bootstrap：负责"把环境装成 manifest 要求的样子"（装包、swap、建目录）；
- verify-env：只读检查，回答"现在能不能开始构建"。

`adapt` 在 preflight 调用 verify_env，不通过就拒绝进入编译。
"""

from __future__ import annotations

import glob
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .env_manifest import (
    profile_headers,
    profile_packages,
    validate_manifest,
)
from .timeutil import now_iso as _now


def _run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def installed_packages() -> dict[str, str]:
    """一次 dpkg-query 拿到所有已安装包；失败返回空。"""
    if shutil.which("dpkg-query") is None:
        return {}
    code, out, _ = _run(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\n"])
    if code != 0:
        return {}
    packages: dict[str, str] = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        name = parts[0].strip()
        version = parts[1].strip()
        status = parts[2].strip() if len(parts) > 2 else ""
        if "installed" not in status and status:
            continue
        if name:
            packages[name] = version
    return packages


def check_packages(packages: list[str], installed: dict[str, str] | None = None) -> dict:
    if installed is None:
        installed = installed_packages()
    missing = [p for p in packages if p not in installed]
    return {
        "ok": not missing,
        "required": len(packages),
        "installed": len(packages) - len(missing),
        "missing": missing,
    }


def check_headers(checks: list[dict]) -> dict:
    """同一个包有多个候选头文件时，命中任意一个即视为满足。"""
    grouped: dict[str, list[str]] = {}
    for check in checks:
        grouped.setdefault(check.get("package", ""), []).append(check.get("pattern", ""))
    details: list[dict] = []
    missing: list[str] = []
    for package, patterns in grouped.items():
        matches: list[str] = []
        for pattern in patterns:
            matches.extend(sorted(glob.glob(pattern)))
        ok = bool(matches)
        details.append(
            {
                "package": package,
                "patterns": patterns,
                "ok": ok,
                "matches": matches[:3],
            }
        )
        if not ok:
            missing.append("%s（%s）" % (package, " / ".join(patterns)))
    return {"ok": not missing, "missing": missing, "details": details}


def check_commands(commands: list[str]) -> dict:
    found: dict[str, str] = {}
    missing: list[str] = []
    for name in commands:
        path = shutil.which(name)
        if path:
            found[name] = path
        else:
            missing.append(name)
    return {"ok": not missing, "missing": missing, "found": found}


_VERSION_FLAG = {
    "meson": ["--version"],
    "ninja": ["--version"],
    "cmake": ["--version"],
    "gcc": ["-dumpfullversion", "-dumpversion"],
    "g++": ["-dumpfullversion", "-dumpversion"],
}


def tool_version(name: str) -> str:
    """读取工具版本；读不到返回空串。"""
    for flag in _VERSION_FLAG.get(name, ["--version"]):
        code, out, err = _run([name, flag], timeout=15)
        text = (out or "") + "\n" + (err or "")
        m = re.search(r"\d+\.\d+(?:\.\d+)*", text)
        if m:
            return m.group(0)
    return ""


def check_tools(requirements: dict) -> dict:
    """按 manifest.checks.tools 校验工具版本。

    `any` 只要求命令存在；`>=x.y.z` 与安装版本做数值比较。
    版本不够时给出可操作建议，避免用户等到 configure 才看到晦涩报错。
    """
    from .differ import version_lt

    details: list[dict] = []
    missing: list[str] = []
    for name, required in requirements.items():
        required = (required or "any").strip()
        version = tool_version(name) if shutil.which(name) else ""
        if not version:
            ok = False
            detail = "未安装或无法读取版本"
        elif required == "any":
            ok = True
            detail = version
        else:
            want = required.lstrip(">=").strip()
            ok = not version_lt(version, want)
            detail = "%s（要求 %s）" % (version, required)
            if not ok and name == "meson":
                detail += "；可 pip3 install --upgrade 'meson>=%s' 或改用兼容版本源码" % want
        details.append({"name": name, "ok": ok, "required": required, "version": version, "detail": detail})
        if not ok:
            missing.append("%s: %s" % (name, detail))
    return {"ok": not missing, "skipped": False, "failed": missing, "details": details}


def check_source(src: str | Path) -> dict:
    from .buildsystems import supported_text
    from .detector import detect_source

    root = Path(src)
    problems: list[str] = []
    if not root.is_dir():
        problems.append("源码目录不存在: %s" % root)
    elif detect_source(root).supported is False:
        problems.append(
            "源码目录缺少受支持的构建系统（当前支持 %s）" % supported_text()
        )
    return {"ok": not problems, "problems": problems, "root": str(root)}


def check_swap(min_gb: int = 4) -> dict:
    try:
        text = Path("/proc/swaps").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"ok": False, "total_gb": 0, "detail": "/proc/swaps 不可读"}
    total_kb = 0
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 4:
            try:
                total_kb += int(parts[2])
            except ValueError:
                continue
    total_gb = round(total_kb / 1024 / 1024, 1)
    return {
        "ok": total_gb >= min_gb,
        "total_gb": total_gb,
        "min_gb": min_gb,
        "detail": "" if total_gb >= min_gb else "swap 不足 %s GB" % min_gb,
    }


def verify(
    manifest: dict,
    mode: str,
    src: str | Path | None = None,
    skip_platform: bool | None = None,
) -> dict:
    """校验环境是否满足给定模式。返回结构化结果，不抛异常。"""
    if skip_platform is None:
        skip_platform = sys.platform != "linux"
    problems = validate_manifest(manifest)
    failures: list[str] = list(problems)

    packages: dict = {"ok": None, "skipped": True, "missing": []}
    headers: dict = {"ok": None, "skipped": True, "missing": []}
    commands: dict = {"ok": None, "skipped": True, "missing": []}
    tools: dict = {"ok": None, "skipped": True, "failed": []}
    source: dict = {"ok": None, "skipped": True}

    try:
        expected_packages = profile_packages(manifest, mode)
        expected_headers = profile_headers(manifest, mode)
    except KeyError as exc:
        failures.append(str(exc))
        expected_packages, expected_headers = [], []

    if skip_platform:
        packages = {"ok": None, "skipped": True, "missing": [], "reason": "非 Linux，跳过包检查"}
        headers = {"ok": None, "skipped": True, "missing": [], "reason": "非 Linux，跳过头文件检查"}
    else:
        packages = check_packages(expected_packages)
        if not packages["ok"]:
            failures.append("缺少软件包: %s" % " ".join(packages["missing"]))
        headers = check_headers(expected_headers)
        if not headers["ok"]:
            failures.append("缺少头文件: %s" % "；".join(headers["missing"]))

    commands = check_commands(list((manifest.get("checks") or {}).get("commands", [])))
    if not commands["ok"] and not skip_platform:
        failures.append("缺少命令: %s" % " ".join(commands["missing"]))

    if skip_platform:
        tools = {"ok": None, "skipped": True, "failed": [], "reason": "非 Linux，跳过工具版本检查"}
    else:
        tools = check_tools((manifest.get("checks") or {}).get("tools", {}) or {})
        if not tools["ok"]:
            failures.append("工具版本不满足: %s" % "；".join(tools["failed"]))

    source_root = Path(src).resolve() if src else Path(
        (manifest.get("source") or {}).get("root", "")
    )
    source = check_source(source_root)
    if not source["ok"] and not skip_platform:
        failures.extend(source["problems"])

    return {
        "schema_version": 1,
        "checked_at": _now(),
        "mode": mode,
        "manifest_hash": manifest.get("manifest_hash", ""),
        "tool_version": manifest.get("tool_version", ""),
        "ok": not failures,
        "failures": failures,
        "checks": {
            "packages": packages,
            "headers": headers,
            "commands": commands,
            "tools": tools,
            "source": source,
        },
    }


def verify_file(path: str | Path, mode: str, src: str | Path | None = None) -> dict:
    import json

    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    return verify(manifest, mode, src=src)
