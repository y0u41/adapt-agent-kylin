"""Meson 适配器：meson setup / ninja / meson install --destdir。"""

from __future__ import annotations

from pathlib import Path

from ..runner import CommandResult, CommandRunner
from .base import BuildAdapter, BuildPaths


class MesonAdapter(BuildAdapter):
    name = "meson"
    display_name = "Meson"

    def detect(self, src: Path) -> bool:
        return (src / "meson.build").is_file()

    def required_tools(self) -> tuple[str, ...]:
        return ("meson", "ninja", "gcc", "g++", "pkg-config")

    def configure(
        self,
        paths: BuildPaths,
        args: list[str],
        runner: CommandRunner,
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["meson", "setup", str(paths.build), str(paths.src), "--prefix=/usr"]
        cmd.extend(arg for arg in args if arg.startswith("--"))
        return runner.run(cmd, "logs/configure.log", timeout=timeout, env=env)

    def build(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        jobs: int = 2,
        timeout: int = 7200,
        target: str | None = None,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["ninja", "-C", str(paths.build), "-j", str(max(1, jobs))]
        if target:
            cmd.append(target)
        return runner.run(cmd, "logs/build.log", timeout=timeout, env=env)

    def install(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        prefix: str = "/usr",
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        # 不用 `meson install --destdir`：该参数 0.54 才加入，麒麟自带 0.53 会报
        # unrecognized arguments。DESTDIR 环境变量从 0.50 起就生效，跨版本更稳。
        install_env = dict(env or {})
        install_env["DESTDIR"] = str(paths.stage)
        cmd = ["meson", "install", "-C", str(paths.build)]
        return runner.run(cmd, "logs/install.log", timeout=timeout, env=install_env)
