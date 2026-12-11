"""构建系统适配器接口。

只负责“怎么配置/编译/安装”，不做依赖决策，也不读写日志内容。
新增构建系统时实现本接口，并在 `buildsystems.__init__` 注册。
"""

from __future__ import annotations

import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..runner import CommandResult, CommandRunner


@dataclass
class BuildPaths:
    """源码、构建目录、暂存目录。"""

    src: Path
    build: Path
    stage: Path

    def ensure(self, fresh: bool = False) -> None:
        if fresh and self.build.exists():
            shutil.rmtree(self.build)
        if fresh and self.stage.exists():
            shutil.rmtree(self.stage)
        self.build.mkdir(parents=True, exist_ok=True)
        self.stage.mkdir(parents=True, exist_ok=True)


class BuildAdapter(ABC):
    """一个构建系统的最小契约。"""

    name: str = ""
    display_name: str = ""

    @abstractmethod
    def detect(self, src: Path) -> bool:
        """源码目录是否属于本构建系统。"""

    @abstractmethod
    def required_tools(self) -> tuple[str, ...]:
        """配置/编译/安装所需的命令。"""

    @abstractmethod
    def configure(
        self,
        paths: BuildPaths,
        args: list[str],
        runner: CommandRunner,
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        """生成构建文件。`args` 是适配器自己的命令行参数。"""

    @abstractmethod
    def build(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        jobs: int = 2,
        timeout: int = 7200,
        target: str | None = None,
        env: dict | None = None,
    ) -> CommandResult:
        """执行编译。"""

    @abstractmethod
    def install(
        self,
        paths: BuildPaths,
        runner: CommandRunner,
        prefix: str = "/usr",
        timeout: int = 300,
        env: dict | None = None,
    ) -> CommandResult:
        """安装到暂存树（DESTDIR），不污染宿主。"""
