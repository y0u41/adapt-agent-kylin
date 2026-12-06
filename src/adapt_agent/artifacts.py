"""产物识别：从 DESTDIR 暂存树里找出 .deb、可执行文件、桌面入口、图标与运行库。

只做事实采集，不推断功能；推断留给 software_profile。
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .runner import which


@dataclass
class ArtifactItem:
    path: str
    kind: str
    size: int = 0
    sha256: str = ""
    executable: bool = False
    target: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ArtifactReport:
    stage: str
    deb: str = ""
    deb_sha256: str = ""
    items: list[ArtifactItem] = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "stage": self.stage,
            "deb": self.deb,
            "deb_sha256": self.deb_sha256,
            "summary": self.summary,
            "items": [i.to_dict() for i in self.items],
        }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_elf(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return fh.read(4) == b"\x7fELF"
    except OSError:
        return False


def _item(stage: Path, path: Path, kind: str) -> ArtifactItem:
    rel = str(path.relative_to(stage)).replace(os.sep, "/")
    target = ""
    if path.is_symlink():
        target = os.readlink(path)
    size = 0 if path.is_symlink() else path.stat().st_size
    digest = "" if path.is_symlink() or not path.is_file() else sha256_file(path)
    return ArtifactItem(
        path=rel,
        kind=kind,
        size=size,
        sha256=digest,
        executable=os.access(path, os.X_OK),
        target=target,
    )


def _collect(stage: Path, base: str, patterns: tuple[str, ...], kind: str) -> list[ArtifactItem]:
    root = stage / base
    if not root.exists():
        return []
    items: list[ArtifactItem] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() and not path.is_symlink():
            continue
        if any(path.match(p) for p in patterns):
            items.append(_item(stage, path, kind))
    return items


def collect_artifacts(stage: str | Path, deb: str | Path | None = None) -> ArtifactReport:
    stage = Path(stage)
    report = ArtifactReport(stage=str(stage))

    # 可执行文件：usr/bin、usr/libexec、usr/lib/<triplet>/<pkg>
    for base in ("usr/bin", "usr/libexec", "usr/lib"):
        root = stage / base
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                # 记录 .so 符号链接，便于核对运行时库布局
                if ".so" in path.name:
                    report.items.append(_item(stage, path, "libraries"))
                continue
            if path.is_file() and is_elf(path):
                # usr/lib 下的 .so 归到 libraries，其余 ELF 归到 binaries
                kind = "libraries" if path.suffix == ".so" or ".so." in path.name else "binaries"
                report.items.append(_item(stage, path, kind))

    report.items.extend(_collect(stage, "usr/share/applications", ("*.desktop",), "desktop"))
    report.items.extend(_collect(stage, "usr/share/icons", ("*.png", "*.svg", "*.xpm"), "icons"))
    report.items.extend(_collect(stage, "usr/share/metainfo", ("*.xml",), "appdata"))
    report.items.extend(_collect(stage, "usr/share/appdata", ("*.xml",), "appdata"))
    report.items.extend(_collect(stage, "usr/share/mime", ("*.xml",), "mime"))
    report.items.extend(_collect(stage, "usr/share/man", ("*.gz", "*.1", "*.5"), "man"))
    report.items.extend(_collect(stage, "usr/share", ("*.qm",), "translations"))
    report.items.extend(_collect(stage, "usr/share/doc", ("*",), "docs"))

    if deb:
        deb_path = Path(deb)
        report.deb = str(deb_path)
        if deb_path.exists():
            report.deb_sha256 = sha256_file(deb_path)
            report.items.append(_item(deb_path.parent, deb_path, "deb"))

    counts: dict[str, int] = {}
    for item in report.items:
        counts[item.kind] = counts.get(item.kind, 0) + 1
    report.summary = {
        "counts": counts,
        "total": len(report.items),
        "has_deb": bool(report.deb),
        "has_binary": counts.get("binaries", 0) > 0,
        "has_desktop": counts.get("desktop", 0) > 0,
        "has_icon": counts.get("icons", 0) > 0,
        "has_appdata": counts.get("appdata", 0) > 0,
    }
    return report


def ldd_missing(binary: str | Path) -> list[str]:
    """返回 ldd 中 not found 的库名；非 Linux 返回空。"""
    if which("ldd") is None:
        return []
    import subprocess

    try:
        proc = subprocess.run(
            ["ldd", str(binary)], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return []
    missing = []
    for line in proc.stdout.splitlines():
        if "not found" in line:
            missing.append(line.strip())
    return missing
