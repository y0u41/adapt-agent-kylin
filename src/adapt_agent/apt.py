"""apt 操作的单一实现：查询已安装包、检查免密 sudo、安装并按需更新源。

bootstrap（环境准备）与 adapt（依赖修复）都调用这里的同一份逻辑，
不再各写一个 `dpkg-query` 解析器和一套"找不到包就 apt-get update 再试"的流程。
"""

from __future__ import annotations

from pathlib import Path

from .runner import CommandResult, CommandRunner, run_capture, which


def installed_packages() -> dict[str, str]:
    """一次 dpkg-query 拿到所有已安装包；失败返回空。"""
    if which("dpkg-query") is None:
        return {}
    code, out, _ = run_capture(
        ["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\n"], timeout=60
    )
    if code != 0:
        return {}
    packages: dict[str, str] = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        name, version = parts[0].strip(), parts[1].strip()
        status = parts[2].strip() if len(parts) > 2 else ""
        if status and "installed" not in status:
            continue
        if name:
            packages[name] = version
    return packages


def sudo_ok() -> bool:
    """先清时间戳，避免把'刚输过密码'误判为免密。"""
    if which("sudo") is None:
        return False
    run_capture(["sudo", "-k"], timeout=10)
    code, _, _ = run_capture(["sudo", "-n", "true"], timeout=10)
    return code == 0


def install(packages: list[str], runner: CommandRunner, log_name: str) -> CommandResult:
    """安装依赖；报"找不到包"时先 apt-get update 再重试一次。"""
    cmd = [
        "sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive",
        "apt-get", "install", "-y", *packages,
    ]
    result = runner.run(cmd, log_name, timeout=1800)
    if not result.ok and "Unable to locate package" in (result.tail or ""):
        runner.run(["sudo", "-n", "apt-get", "update"], "logs/apt-update.log", timeout=900)
        result = runner.run(cmd, log_name, timeout=1800)
    return result
