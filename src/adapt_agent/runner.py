"""命令执行与日志：复赛链路里所有外部命令都走这里。

设计目标：
- 日志完整落盘（构建日志可达数十 MB，不能只放内存）；
- 超时可控，超时后杀进程组，避免 cmake/ninja 子进程残留；
- 记录退出码、耗时、日志尾部，供诊断与报告引用；
- 可选写 events.jsonl，形成时间线。
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .files import tail_text
from .timeutil import now_iso

__all__ = ["CommandRunner", "CommandResult", "CommandError", "now_iso", "which", "tail_text"]


def which(name: str) -> str | None:
    return shutil.which(name)


@dataclass
class CommandResult:
    cmd: list[str]
    cwd: str
    log: str
    exit_code: int
    duration_s: float
    timed_out: bool = False
    started_at: str = ""
    finished_at: str = ""
    tail: str = ""
    meta: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    def to_dict(self) -> dict:
        return asdict(self)


class CommandError(RuntimeError):
    def __init__(self, result: CommandResult):
        self.result = result
        super().__init__(
            "命令失败 exit=%s timeout=%s: %s（日志 %s）"
            % (result.exit_code, result.timed_out, " ".join(result.cmd), result.log)
        )


def _archive_previous_log(log_path: Path) -> None:
    """重试前保留上一轮日志，避免触发修复的那次失败被覆盖。

    第一轮写 `configure.log`；重试时把它改名为 `configure.1.log`，
    再重试依次是 `.2`、`.3`……当前轮的日志仍然固定在原路径，报告与
    escalate 的引用不需要变化。
    """
    if not log_path.exists() or log_path.stat().st_size == 0:
        return
    index = 1
    while True:
        candidate = log_path.with_name("%s.%d%s" % (log_path.stem, index, log_path.suffix))
        if not candidate.exists():
            log_path.rename(candidate)
            return
        index += 1


class CommandRunner:
    def __init__(
        self,
        log_dir: str | Path,
        events_path: str | Path | None = None,
        env: dict | None = None,
        default_timeout: int = 600,
    ) -> None:
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = Path(events_path) if events_path else None
        # 解析工具输出（readelf/ldd/dpkg/apt）时不能受中文 locale 影响。
        # 麒麟默认 LANG=zh_CN，readelf 会输出“共享库：[...]”，按英文正则解析会得到空列表。
        self.env = {**os.environ, "LC_ALL": "C", "LANG": "C", **(env or {})}
        self.default_timeout = default_timeout

    def _event(self, payload: dict) -> None:
        if not self.events_path:
            return
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def run(
        self,
        cmd: list[str],
        log_name: str,
        cwd: str | Path | None = None,
        timeout: int | None = None,
        check: bool = False,
        env: dict | None = None,
    ) -> CommandResult:
        log_path = Path(log_name)
        if not log_path.is_absolute():
            log_path = self.log_dir / log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)
        _archive_previous_log(log_path)

        timeout = self.default_timeout if timeout is None else timeout
        cwd_str = str(cwd or Path.cwd())
        merged_env = {**self.env, **(env or {})}
        started_at = now_iso()
        t0 = time.monotonic()

        with log_path.open("wb") as log_fp:
            header = (
                "# cmd: %s\n# cwd: %s\n# started: %s\n# timeout: %ss\n"
                % (" ".join(cmd), cwd_str, started_at, timeout)
            )
            log_fp.write(header.encode("utf-8"))
            log_fp.flush()

            proc = subprocess.Popen(
                cmd,
                cwd=cwd_str,
                env=merged_env,
                stdout=log_fp,
                stderr=subprocess.STDOUT,
                start_new_session=(os.name != "nt"),
            )

            timed_out = False
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(proc)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                # 超时统一记 124，避免不同平台 kill 后返回 1/0
                exit_code = 124

            duration = round(time.monotonic() - t0, 3)
            finished_at = now_iso()
            log_fp.write(
                (
                    "# exit: %s\n# timed_out: %s\n# duration: %ss\n# finished: %s\n"
                    % (exit_code, timed_out, duration, finished_at)
                ).encode("utf-8")
            )

        result = CommandResult(
            cmd=cmd,
            cwd=cwd_str,
            log=str(log_path),
            exit_code=exit_code,
            duration_s=duration,
            timed_out=timed_out,
            started_at=started_at,
            finished_at=finished_at,
            tail=tail_text(log_path, 6000),
        )
        self._event(
            {
                "ts": finished_at,
                "cmd": cmd,
                "cwd": cwd_str,
                "exit": exit_code,
                "timed_out": timed_out,
                "duration_s": duration,
                "log": str(log_path),
            }
        )
        if check and not result.ok:
            raise CommandError(result)
        return result


def run_capture(
    cmd: list[str],
    timeout: int = 30,
    env: dict | None = None,
    cwd: str | Path | None = None,
) -> tuple[int, str, str]:
    """轻量命令捕获（不走日志），用于 sudo/apt 预检这类短命令。

    全包只有这里直接调用 subprocess；需要留痕的命令请用 CommandRunner.run。
    默认固定 LC_ALL=C：解析 readelf/ldd/dpkg 输出不能依赖系统语言。
    """
    merged_env = {**os.environ, "LC_ALL": "C", "LANG": "C", **(env or {})}
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=merged_env,
            cwd=str(cwd) if cwd else None,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", errors="replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", errors="replace")
        return 124, out, err or "timeout"
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        proc.kill()
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)  # type: ignore[attr-defined]  # 仅 POSIX 分支
    except (ProcessLookupError, PermissionError):
        try:
            proc.kill()
        except ProcessLookupError:
            pass
