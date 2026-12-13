"""Autotools 适配器：configure / make / make install DESTDIR。"""

from __future__ import annotations

from pathlib import Path

from ..runner import CommandResult, CommandRunner
from .base import BuildAdapter, BuildPaths


class AutotoolsAdapter(BuildAdapter):
    name = "autotools"
    display_name = "Autotools"

    def detect(self, src: Path) -> bool:
        # 只接管已经生成好 configure 的发布包。只有 configure.ac / Makefile.am
        # 的源码需要 autoreconf，本工具不代跑，按"不支持"上报，避免执行必然失败的 ./configure。
        return (src / "configure").is_file()

    def required_tools(self) -> tuple[str, ...]:
        return ("make", "gcc", "g++", "pkg-config", "bash")

    def _configure_args(self, args: list[str]) -> list[str]:
        # CMake 专用参数（-D/-G）对 Autotools 无意义；只保留 --with/--disable 等长参数。
        return [arg for arg in args if arg.startswith("--")]

    def configure(
        self,
        paths: BuildPaths,
        args: list[str],
        runner: CommandRunner,
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["bash", str(paths.src / "configure"), "--prefix=/usr"]
        cmd.extend(self._configure_args(args))
        return runner.run(
            cmd, "logs/configure.log", cwd=paths.build, timeout=timeout, env=env
        )

    def build(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        jobs: int = 2,
        timeout: int = 7200,
        target: str | None = None,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["make", "-j%d" % max(1, jobs)]
        if target:
            cmd.append(target)
        return runner.run(cmd, "logs/build.log", cwd=paths.build, timeout=timeout, env=env)

    def install(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        prefix: str = "/usr",
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["make", "install"]
        merged = {"DESTDIR": str(paths.stage), **(env or {})}
        return runner.run(
            cmd, "logs/install.log", cwd=paths.build, timeout=timeout, env=merged
        )
