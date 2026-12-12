"""安装冒烟：dpkg -i、版本输出、desktop 校验与依赖闭包。"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TYPE_CHECKING

from ..artifacts import ldd_missing
from ..packager import deb_fields
from ..runner import run_capture, which
from .binary import detect_binary_version

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def smoke_test(pipe: "AdaptPipeline", preserve_install: bool = False) -> None:
    t0 = time.monotonic()
    if not pipe.opt.verify:
        pipe.mark("verify", "skipped", reason="--no-verify")
        return

    previous: dict = {}
    previous_path = pipe.out / "verify.json"
    if preserve_install and previous_path.exists():
        try:
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            previous = {}

    deb = pipe.state.get("deb", {}).get("path", "")
    artifacts = json.loads((pipe.out / "artifacts.json").read_text(encoding="utf-8"))
    main = pipe.state.get("deb", {}).get("main_binary") or ""
    main_path = pipe.out / "stage" / main if main else None
    result = {
        "deb_readable": bool(deb and Path(deb).exists()),
        "deb_fields": deb_fields(Path(deb)) if deb and Path(deb).exists() else {},
        "install_ok": previous.get("install_ok", False) if preserve_install else False,
        "install_skipped": previous.get("install_skipped", True)
        if preserve_install
        else not pipe.opt.install_deb,
        "install_log": previous.get("install_log", "") if preserve_install else "",
        "version_output": "",
        "desktop_ok": False,
        "desktop_skipped": True,
        "desktop_log": "",
        "ldd_missing": ldd_missing(main_path) if main_path else [],
    }

    desktop_files = [i for i in artifacts.get("items", []) if i.get("kind") == "desktop"]
    if desktop_files and which("desktop-file-validate"):
        desktop_path = pipe.out / "stage" / desktop_files[0]["path"]
        code, out, err = run_capture(["desktop-file-validate", str(desktop_path)])
        result["desktop_skipped"] = False
        result["desktop_ok"] = code == 0
        result["desktop_log"] = (out + err).strip()

    if pipe.opt.install_deb and deb and not preserve_install:
        install = pipe.runner.run(
            ["sudo", "-n", "dpkg", "-i", deb], "logs/install-deb.log", timeout=300
        )
        result["install_ok"] = install.ok
        result["install_skipped"] = False
        result["install_log"] = install.log
        pipe.record_decision(
            "install_deb",
            Path(deb).name,
            "安装冒烟：用 dpkg -i 安装刚生成的包",
            "dpkg -i 返回 0",
            result="ok" if install.ok else "fail",
            phase="verify",
            evidence="logs/install-deb.log",
        )

    if main_path and main_path.exists():
        version, version_error = detect_binary_version(main_path)
        if version:
            result["version_output"] = version
            pipe.state["binary_version"] = version
            pipe.save_state()
        else:
            result["version_error"] = version_error

    (pipe.out / "verify.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    duration = round(time.monotonic() - t0, 3)
    if not result["install_ok"] and not result["install_skipped"]:
        # 安装是流水线自己要求的动作，它失败了就不能再把整轮记为成功。
        pipe.mark("verify", "fail", duration_s=duration, install_ok=False, desktop_ok=result["desktop_ok"])
        raise RuntimeError("安装冒烟失败（dpkg -i 返回非 0），见 logs/install-deb.log")
    pipe.mark(
        "verify",
        "ok" if result["deb_readable"] and not result["ldd_missing"] else "warn",
        duration_s=duration,
        install_ok=result["install_ok"],
        desktop_ok=result["desktop_ok"],
    )
