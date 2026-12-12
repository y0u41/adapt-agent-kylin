"""把 DESTDIR 暂存树打成 .deb。

上游没有 CPack DEB 规则时，这里自己生成 control：
- 文件树由构建系统的 install 步骤产出（CMake / Autotools / Meson 均可）；
- Depends 优先用 `dpkg-shlibdeps` 求解，失败则 `ldd` + `dpkg -S` 回退；
- 用 `dpkg-deb --build --root-owner-group` 打包，不依赖 checkinstall。
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .runner import CommandResult, CommandRunner, which


@dataclass
class DebMeta:
    package: str
    version: str
    architecture: str = "amd64"
    maintainer: str = "Adapt Agent <adapt-agent@example.invalid>"
    section: str = "utils"
    priority: str = "optional"
    homepage: str = ""
    summary: str = ""
    description: str = ""
    depends: list[str] = field(default_factory=list)
    recommends: list[str] = field(default_factory=list)
    replaces: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _run_capture(cmd: list[str], cwd: str | Path | None = None) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _autotools_identity(src: Path) -> tuple[str, str]:
    """从 configure.ac / configure.in 的 AC_INIT 取 (name, version)。"""
    for name in ("configure.ac", "configure.in"):
        path = src / name
        if not path.exists():
            continue
        text = _read(path)
        m = re.search(r"AC_INIT\s*\(\s*\[?([A-Za-z0-9_.+-]+)\]?\s*,\s*\[?([0-9][0-9A-Za-z.+-]*)\]?", text)
        if m:
            return m.group(1), m.group(2)
    configure = src / "configure"
    if configure.is_file():
        text = _read(configure)
        name_match = re.search(r"PACKAGE_NAME='([^']+)'", text)
        version_match = re.search(r"PACKAGE_VERSION='([^']+)'", text)
        if name_match and version_match:
            return name_match.group(1), version_match.group(1)
    return "", ""


def _meson_identity(src: Path) -> tuple[str, str]:
    """从 meson.build 的 project() 取 (name, version)。"""
    path = src / "meson.build"
    if not path.exists():
        return "", ""
    text = _read(path)
    m = re.search(
        r"project\s*\(\s*'([^']+)'[^)]*?version\s*:\s*'([0-9][^']*)'",
        text,
        re.I | re.S,
    )
    if m:
        return m.group(1), m.group(2)
    return "", ""


def _split_dir_name(name: str) -> tuple[str, str]:
    """`lz4-1.9.4` / `zlib_v1.3.1` → (`lz4`, `1.9.4`)；不符合则返回 (name, "")。"""
    m = re.match(r"^(.+?)[-_]v?(\d+(?:\.\d+)*)$", name, re.I)
    if m:
        return m.group(1), m.group(2)
    return name, ""


def detect_package_name(src: Path) -> str:
    """按 CMake -> Meson -> Autotools -> 目录名 的顺序取项目名。"""
    cmake = src / "CMakeLists.txt"
    if cmake.exists():
        m = re.search(r"project\s*\(\s*([A-Za-z0-9_.+-]+)", _read(cmake), re.I)
        if m:
            return m.group(1).lower()
    for identity in (_meson_identity(src), _autotools_identity(src)):
        if identity[0]:
            return identity[0].lower()
    name, _ = _split_dir_name(src.name)
    return name.lower()


def detect_version(src: Path) -> str:
    cmake = src / "CMakeLists.txt"
    if cmake.exists():
        text = _read(cmake)
        m = re.search(
            r"project\s*\([^)]*?VERSION\s+([0-9]+(?:\.[0-9]+)*)", text, re.I | re.S
        )
        if m:
            return m.group(1)
        # 通用形式：<PROJECT>_VERSION_MAJOR / MINOR / PATCH
        parts: list[str] = []
        for key in ("MAJOR", "MINOR", "PATCH"):
            m = re.search(
                r"set\s*\(\s*[A-Za-z0-9_]+_VERSION_%s\s+\"?([0-9]+)\"?" % key,
                text,
                re.I,
            )
            if not m:
                parts = []
                break
            parts.append(m.group(1))
        if parts:
            return ".".join(parts)
    for name, version in (_meson_identity(src), _autotools_identity(src)):
        if version:
            return version
    for name in (".version", "VERSION"):
        version_file = src / name
        if version_file.exists():
            value = _read(version_file).strip()
            if re.match(r"^[0-9]+(?:\.[0-9]+)*", value):
                return value
    _, dir_version = _split_dir_name(src.name)
    if dir_version:
        return dir_version
    return "0.0.0"


def detect_architecture() -> str:
    code, out, _ = _run_capture(["dpkg", "--print-architecture"])
    return out.strip() if code == 0 and out.strip() else "amd64"


def installed_size_kb(stage: Path) -> int:
    total = 0
    for path in stage.rglob("*"):
        if path.is_file() and not path.is_symlink():
            total += path.stat().st_size
    return max(1, total // 1024)


def file_conflicts(stage: Path, own_package: str) -> list[str]:
    """暂存树里已被系统包占用的路径 → 需要声明的 `Replaces` 包名。

    重新打包的软件（如 zlib）会把系统包已有的头文件/库再装一遍，
    dpkg 默认拒绝覆盖；声明 Replaces 才是标准做法，不靠 `--force-overwrite`。
    """
    owners: set[str] = set()
    for path in stage.rglob("*"):
        if not path.is_file() and not path.is_symlink():
            continue
        rel = path.relative_to(stage).as_posix()
        code, out, _ = _run_capture(["dpkg-query", "-S", "/" + rel])
        if code != 0 or not out:
            continue
        for line in out.splitlines():
            if ": " not in line:
                continue
            left = line.split(": ", 1)[0]
            if "diversion" in left:
                continue
            name = left.split(":")[0].strip()
            if not name or name == own_package:
                continue
            owners.add(name)
    return sorted(owners)


def control_text(meta: DebMeta, installed_size: int) -> str:
    lines = [
        "Package: %s" % meta.package,
        "Version: %s" % meta.version,
        "Section: %s" % meta.section,
        "Priority: %s" % meta.priority,
        "Architecture: %s" % meta.architecture,
        "Maintainer: %s" % meta.maintainer,
        "Installed-Size: %d" % installed_size,
    ]
    if meta.depends:
        lines.append("Depends: %s" % ", ".join(meta.depends))
    if meta.recommends:
        lines.append("Recommends: %s" % ", ".join(meta.recommends))
    if meta.replaces:
        lines.append("Replaces: %s" % ", ".join(meta.replaces))
    if meta.homepage:
        lines.append("Homepage: %s" % meta.homepage)
    summary = meta.summary or "Automatically packaged by adapt-agent"
    lines.append("Description: %s" % summary)
    for line in (meta.description or "").splitlines():
        if line.strip():
            lines.append(" %s" % line.strip())
    return "\n".join(lines) + "\n"


def _parse_shlibs_depends(text: str) -> list[str]:
    for line in text.splitlines():
        if line.startswith("shlibs:Depends="):
            value = line.split("=", 1)[1].strip()
            return [p.strip() for p in value.split(",") if p.strip()]
    return []


def _depend_names(depends: list[str]) -> set[str]:
    """从带版本约束和替代关系的 Depends 里取包名。"""
    names: set[str] = set()
    for item in depends:
        for alternative in item.split("|"):
            name = alternative.split("(", 1)[0].strip()
            if name:
                names.add(name.split(":", 1)[0].strip())
    return names


@dataclass
class DependsResult:
    depends: list[str]
    method: str  # shlibdeps | ldd | none
    log: str
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def needed_libraries(binary: Path) -> list[str]:
    """读 ELF 的直接依赖（NEEDED）；读不到返回空列表，由调用方如实记录。"""
    code, out, _ = _run_capture(["readelf", "-d", str(binary)])
    if code != 0:
        code, out, _ = _run_capture(["objdump", "-p", str(binary)])
    if code != 0:
        return []
    return sorted(set(re.findall(r"\(NEEDED\)\s+Shared library:\s+\[([^\]]+)\]", out)))


def library_paths(binary: Path) -> dict[str, str]:
    """ldd 输出的「库名 → 实际路径」；解析不出来时返回空字典。"""
    code, out, _ = _run_capture(["ldd", str(binary)])
    if code != 0:
        return {}
    mapping: dict[str, str] = {}
    for line in out.splitlines():
        if "=>" in line:
            left, right = line.split("=>", 1)
            if "not found" in right:
                continue
            target = right.strip().split(" ")[0]
            lib = left.strip()
        elif line.strip().startswith("/"):
            target = line.strip().split(" ")[0]
            lib = Path(target).name
        else:
            continue
        if target and Path(target).exists():
            mapping.setdefault(lib, target)
    return mapping


def owning_package(path: str) -> str:
    code, out, _ = _run_capture(["dpkg", "-S", path])
    if code != 0 or not out:
        return ""
    first = out.splitlines()[0]
    name = first.split(":", 1)[0].strip() if ": " in first else first.split(":", 1)[0].strip()
    return name.split(":", 1)[0].strip()


def resolve_depends(
    stage: Path,
    binary_rel: str,
    package: str,
    log_dir: str | Path | None = None,
) -> DependsResult:
    """求 Depends，并留下完整日志。失败时不悄悄降级，而是把问题列出来。

    发布轮曾出现 dpkg-shlibdeps 失败后走 ldd 备用方案、结果又缺了 Qt5 等直接依赖的情况。
    现在每一步都写 `logs/package-deps.log`，并且用 readelf 的 NEEDED 列表反查：
    每个有归属包的直接依赖都必须出现在 Depends 里，否则拒绝打包。
    """
    base = Path(log_dir) if log_dir else stage.parent
    log_path = base / "logs" / "package-deps.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = ["# 运行时依赖求解\n"]
    notes: list[str] = []
    problems: list[str] = []

    if not binary_rel:
        lines.append("# 没有主二进制，跳过依赖求解\n")
        log_path.write_text("".join(lines), encoding="utf-8")
        return DependsResult(depends=[], method="none", log=str(log_path), problems=problems)

    binary = stage / binary_rel
    if not binary.exists():
        problems.append("主二进制不存在：%s" % binary_rel)
        log_path.write_text("".join(lines), encoding="utf-8")
        return DependsResult(depends=[], method="none", log=str(log_path), problems=problems)

    with tempfile.TemporaryDirectory(prefix="adapt-deb-") as tmp:
        debian = Path(tmp) / "debian"
        debian.mkdir()
        (debian / "control").write_text(
            "Source: %s\n\nPackage: %s\nArchitecture: any\n"
            "Maintainer: adapt-agent <adapt-agent@example.invalid>\n"
            "Description: temp control for dpkg-shlibdeps\n" % (package, package),
            encoding="utf-8",
        )
        cmd = ["dpkg-shlibdeps", "-O", str(binary.resolve())]
        code, out, err = _run_capture(cmd, cwd=tmp)
        lines.append("# cmd: %s\n# cwd: %s\n# exit: %s\n" % (" ".join(cmd), tmp, code))
        lines.append(out + ("\n" + err if err else "") + "\n")

    depends = _parse_shlibs_depends(out)
    if code == 0 and depends:
        method = "shlibdeps"
    else:
        method = "ldd"
        reason = "dpkg-shlibdeps 失败" if code != 0 else "dpkg-shlibdeps 未输出依赖"
        notes.append("%s，改用 ldd 结果；该结果必须覆盖所有直接依赖" % reason)
        lines.append("# fallback: %s\n" % reason)
        depends = ldd_depends(stage, binary_rel)
        lines.append("# ldd 解析出的包: %s\n" % ", ".join(depends))

    # 完整性校验：NEEDED 里的每个库，若能查到归属包，就必须出现在 Depends 中。
    needed = needed_libraries(binary)
    mapping = library_paths(binary)
    names = _depend_names(depends)
    lines.append("# NEEDED: %s\n" % ", ".join(needed))
    lines.append("# ldd 路径: %s\n" % ", ".join("%s=%s" % kv for kv in sorted(mapping.items())))
    if needed:
        if not mapping:
            problems.append("ldd 无法解析直接依赖，不能确认 Depends 完整")
        else:
            for lib in needed:
                path = mapping.get(lib)
                if not path:
                    problems.append("直接依赖 %s 无法解析为文件，不能确认 Depends 完整" % lib)
                    continue
                pkg = owning_package(path)
                lines.append("# %s -> %s\n" % (lib, pkg or "无归属包"))
                if pkg and pkg not in names:
                    problems.append("直接依赖 %s（归属 %s）未列入 Depends" % (lib, pkg))

    log_path.write_text("".join(lines), encoding="utf-8")
    return DependsResult(
        depends=depends or ["libc6"],
        method=method,
        log=str(log_path),
        problems=problems,
        notes=notes,
    )


def shlibs_depends(
    stage: Path,
    binary_rel: str = "",
    package: str = "",
) -> list[str]:
    """用 dpkg-shlibdeps 求运行时依赖；失败返回空列表。"""
    if not binary_rel or which("dpkg-shlibdeps") is None:
        return []
    binary = stage / binary_rel
    if not binary.exists():
        return []
    with tempfile.TemporaryDirectory(prefix="adapt-deb-") as tmp:
        debian = Path(tmp) / "debian"
        debian.mkdir()
        (debian / "control").write_text(
            "Source: %s\n\nPackage: %s\nArchitecture: any\n"
            "Maintainer: adapt-agent <adapt-agent@example.invalid>\n"
            "Description: temp control for dpkg-shlibdeps\n" % (package, package),
            encoding="utf-8",
        )
        code, out, _ = _run_capture(
            ["dpkg-shlibdeps", "-O", str(binary.resolve())], cwd=tmp
        )
        if code != 0:
            return []
        return _parse_shlibs_depends(out)


def ldd_depends(stage: Path, binary_rel: str = "") -> list[str]:
    """回退方案：ldd → dpkg -S → 包名。"""
    if not binary_rel:
        return []
    binary = stage / binary_rel
    if not binary.exists() or which("ldd") is None:
        return []
    code, out, _ = _run_capture(["ldd", str(binary)])
    if code != 0:
        return []
    packages: set[str] = set()
    for line in out.splitlines():
        if "=>" in line:
            target = line.split("=>", 1)[1].strip().split(" ")[0]
        elif line.strip().startswith("/"):
            target = line.strip().split(" ")[0]
        else:
            continue
        if not target or not Path(target).exists():
            continue
        code_s, out_s, _ = _run_capture(["dpkg", "-S", target])
        if code_s != 0:
            continue
        # 输出形如：libc6:amd64: /lib/x86_64-linux-gnu/libc.so.6
        pkg = out_s.split(":", 1)[0].strip()
        if pkg:
            packages.add(pkg)
    return sorted(packages)


def write_control(stage: Path, meta: DebMeta) -> Path:
    debian = stage / "DEBIAN"
    debian.mkdir(parents=True, exist_ok=True)
    control = debian / "control"
    control.write_text(control_text(meta, installed_size_kb(stage)), encoding="utf-8")
    return control


def build_deb(
    stage: Path,
    out_deb: Path,
    meta: DebMeta,
    runner: CommandRunner | None = None,
) -> CommandResult:
    """由暂存树构建 .deb；失败时保留日志与中间产物。"""
    if which("dpkg-deb") is None:
        raise RuntimeError("dpkg-deb 不可用；请在 Debian/麒麟环境运行打包")
    write_control(stage, meta)
    out_deb.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["dpkg-deb", "--build", "--root-owner-group", str(stage), str(out_deb)]
    if runner is not None:
        return runner.run(cmd, "logs/package.log", timeout=300)
    code, out, err = _run_capture(cmd)
    return CommandResult(
        cmd=cmd,
        cwd=str(Path.cwd()),
        log="",
        exit_code=code,
        duration_s=0.0,
        tail=(out + err)[-6000:],
    )


def deb_fields(deb: Path) -> dict:
    code, out, _ = _run_capture(["dpkg-deb", "--field", str(deb)])
    fields: dict[str, str] = {}
    if code != 0:
        return fields
    key = ""
    for line in out.splitlines():
        if line.startswith(" ") and key:
            fields[key] += " " + line.strip()
        elif ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            fields[key] = value.strip()
    return fields


def deb_contents(deb: Path) -> list[str]:
    code, out, _ = _run_capture(["dpkg-deb", "--contents", str(deb)])
    if code != 0:
        return []
    return [line for line in out.splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_main_binary(stage: Path, package: str) -> str | None:
    candidates = [stage / "usr" / "bin" / package, stage / "usr" / "bin" / ("%s-bin" % package)]
    for cand in candidates:
        if cand.exists():
            return str(cand.relative_to(stage)).replace("\\", "/")
    bindir = stage / "usr" / "bin"
    if bindir.exists():
        for path in sorted(bindir.iterdir()):
            if not path.is_file() or path.is_symlink():
                continue
            try:
                if path.read_bytes()[:4] == b"\x7fELF":
                    return str(path.relative_to(stage)).replace("\\", "/")
            except OSError:
                continue
    return None


def package_summary(stage: Path, meta: DebMeta, deb: Path) -> dict:
    fields = deb_fields(deb)
    return {
        "meta": meta.to_dict(),
        "deb": str(deb),
        "sha256": sha256_file(deb),
        "size": deb.stat().st_size,
        "fields": fields,
        "contents_count": len(deb_contents(deb)),
        "main_binary": find_main_binary(stage, meta.package),
    }


def ensure_tools() -> list[str]:
    missing = [t for t in ("dpkg-deb", "dpkg") if shutil.which(t) is None]
    return missing
