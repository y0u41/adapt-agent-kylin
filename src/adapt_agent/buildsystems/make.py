"""Make 适配器：没有 configure、没有 CMake/Meson，只有一个 Makefile。

与其它适配器的差异：
- Make 不支持真正的 out-of-tree，构建与安装都在源码目录执行；
- 安装靠 `make install DESTDIR=<stage> PREFIX=/usr`，优先用 DESTDIR 而不是改路径；
- `configure` 阶段只做能力确认（`make --version`），日志照样落盘，保持阶段产物一致。
"""

from __future__ import annotations

from pathlib import Path

from ..runner import CommandResult, CommandRunner
from .base import BuildAdapter, BuildPaths

MAKEFILE_NAMES = ("Makefile", "makefile", "GNUmakefile")


class MakeAdapter(BuildAdapter):
    name = "make"
    display_name = "Make"

    def detect(self, src: Path) -> bool:
        return any((src / name).is_file() for name in MAKEFILE_NAMES)

    def required_tools(self) -> tuple[str, ...]:
        return ("make", "gcc", "g++")

    def configure(
        self,
        paths: BuildPaths,
        args: list[str],
        runner: CommandRunner,
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        return runner.run(["make", "--version"], "logs/configure.log", timeout=60, env=env)

    def build(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        jobs: int = 2,
        timeout: int = 7200,
        target: str | None = None,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["make", "-j", str(max(1, jobs))]
        if target:
            cmd.append(target)
        return runner.run(cmd, "logs/build.log", cwd=paths.src, timeout=timeout, env=env)

    def install(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        prefix: str = "/usr",
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = [
            "make",
            "install",
            "DESTDIR=%s" % paths.stage,
            "PREFIX=%s" % prefix,
            "prefix=%s" % prefix,
        ]
        return runner.run(cmd, "logs/install.log", cwd=paths.src, timeout=timeout, env=env)
