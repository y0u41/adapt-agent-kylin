"""CMake 适配器：行为与 v0.3 完全一致，只把命令构造集中到这里。"""

from __future__ import annotations

from pathlib import Path

from ..runner import CommandResult, CommandRunner
from .base import BuildAdapter, BuildPaths


class CmakeAdapter(BuildAdapter):
    name = "cmake"
    display_name = "CMake"

    def detect(self, src: Path) -> bool:
        return (src / "CMakeLists.txt").is_file()

    def required_tools(self) -> tuple[str, ...]:
        return ("cmake", "ninja", "gcc", "g++", "pkg-config")

    def configure(
        self,
        paths: BuildPaths,
        args: list[str],
        runner: CommandRunner,
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        effective = list(args)
        # 有些项目（如 zlib）把 ${CMAKE_INSTALL_PREFIX} 烘进绝对 DESTINATION，
        # 只靠 `cmake --install --prefix` 改不动，必须在 configure 阶段就定下来。
        if not any(arg.split("=", 1)[0] == "-DCMAKE_INSTALL_PREFIX" for arg in effective):
            effective.insert(0, "-DCMAKE_INSTALL_PREFIX=/usr")
        cmd = ["cmake", "-S", str(paths.src), "-B", str(paths.build), *effective]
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
        cmd = ["cmake", "--build", str(paths.build), "--parallel", str(max(1, jobs))]
        if target:
            cmd.extend(["--target", target])
        return runner.run(cmd, "logs/build.log", timeout=timeout, env=env)

    def install(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        prefix: str = "/usr",
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        cmd = ["cmake", "--install", str(paths.build), "--prefix", prefix]
        merged = {"DESTDIR": str(paths.stage), **(env or {})}
        return runner.run(cmd, "logs/install.log", timeout=timeout, env=merged)
