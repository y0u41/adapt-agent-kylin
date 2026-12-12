"""差异建模：把"工程声明"与"环境现状"比对成可行动的三类差异。

三类结果：
    missing        声明必需，但环境没有对应软件包
    version_low    已安装，但版本低于工程要求
    unknown        知识库没有映射，需要人工/LLM 判断（显式暴露，不猜）
附加：
    optional       声明为可选，仅提示，不计入阻塞项
    ok             满足
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .profiler import RepoProfile
from .timeutil import now_iso as _now

KB_PATH = Path(__file__).parent / "data" / "deps-kb.json"
VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")


@dataclass
class DiffItem:
    name: str
    source: str            # cmake | debian
    status: str            # ok | missing | version_low | unknown | optional
    apt: list[str] = field(default_factory=list)
    required_version: str | None = None
    installed: dict = field(default_factory=dict)
    note: str = ""
    evidence: str = ""


@dataclass
class DiffResult:
    items: list[DiffItem]
    summary: dict

    def to_dict(self) -> dict:
        return {"summary": self.summary, "items": [asdict(i) for i in self.items]}


def load_kb(path: Path = KB_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def version_tuple(value: str) -> tuple[int, ...]:
    parts = [int(p) for p in re.findall(r"\d+", value)]
    return tuple(parts) if parts else (0,)


def is_numeric_version(value: str | None) -> bool:
    """版本串是否以数字开头。pkg-config 的输出里混进描述词时（如 "Qt5"），不参与比较。"""
    return bool(value) and bool(re.match(r"^\d", value or ""))


def version_lt(a: str, b: str) -> bool:
    ta, tb = version_tuple(a), version_tuple(b)
    width = max(len(ta), len(tb))
    ta += (0,) * (width - len(ta))
    tb += (0,) * (width - len(tb))
    return ta < tb


def _lookup(kb: dict, name: str) -> dict | None:
    for entry in kb.get("mappings", []):
        if entry["find_package"].lower() == name.lower():
            return entry
    return None


def _diff_declared(
    profile: RepoProfile,
    apt_installed: dict[str, str],
    pkg_config: dict[str, str],
    kb: dict,
) -> list[DiffItem]:
    """比对源码声明的依赖与当前环境。"""
    items: list[DiffItem] = []
    seen: set[tuple[str, str]] = set()
    for dep in profile.find_packages:
        if (dep.name, dep.kind) in seen:
            continue
        seen.add((dep.name, dep.kind))
        entry = _lookup(kb, dep.name)
        evidence = f"{dep.file} [{dep.kind}]" + (f" (guarded by {dep.guarded_by})" if dep.guarded_by else "")
        extra_note = "find_library 声明：缺库通常在链接期报错" if dep.kind == "library" else ""

        if entry is None:
            items.append(
                DiffItem(
                    name=dep.name,
                    source="cmake",
                    status="unknown",
                    required_version=dep.version,
                    note="知识库无映射，需补充映射规则（不要猜测包名）" + (f"；{extra_note}" if extra_note else ""),
                    evidence=evidence,
                )
            )
            continue

        apt_pkgs = list(entry.get("apt", []))
        hints = kb.get("component_hints", {}).get(dep.name, {})
        for component in dep.components:
            apt_pkgs.extend(hints.get(component, []))
        apt_pkgs = list(dict.fromkeys(apt_pkgs))
        installed = {pkg: apt_installed[pkg] for pkg in apt_pkgs if pkg in apt_installed}
        status, extra_notes = _version_status(dep, entry, apt_installed, pkg_config, apt_pkgs, installed)
        if not dep.required and status != "ok":
            status = "optional"

        base_note = entry.get("note", "") or extra_note
        if extra_notes:
            base_note = "；".join([base_note] + extra_notes) if base_note else "；".join(extra_notes)
        items.append(
            DiffItem(
                name=dep.name,
                source="cmake",
                status=status,
                apt=apt_pkgs,
                required_version=dep.version,
                installed=installed,
                note=base_note,
                evidence=evidence,
            )
        )
    return items


def _version_status(dep, entry: dict, apt_installed: dict[str, str], pkg_config: dict[str, str],
                    apt_pkgs: list[str], installed: dict) -> tuple[str, list[str]]:
    """判断缺失与版本偏低；版本不可比较时不下结论。"""
    missing = [pkg for pkg in apt_pkgs if pkg not in apt_installed]
    if missing:
        return "missing", []
    if not dep.version:
        return "ok", []
    notes: list[str] = []
    status = "ok"
    for module in entry.get("pkg_config", []):
        current = pkg_config.get(module)
        if not current:
            continue
        if not (is_numeric_version(current) and is_numeric_version(dep.version)):
            notes.append("%s 的版本不是数字（%s），未参与比较" % (module, current))
            continue
        if version_lt(current, dep.version):
            status = "version_low"
            installed[module] = current
    return status, notes


def _diff_debian(profile: RepoProfile, apt_installed: dict[str, str]) -> list[DiffItem]:
    """debian/control 里的构建依赖单独比对。"""
    return [
        DiffItem(
            name=pkg,
            source="debian",
            status="missing",
            apt=[pkg],
            note="debian/control 声明的构建依赖",
            evidence="debian/control",
        )
        for pkg in profile.debian_build_depends
        if pkg not in apt_installed
    ]


def diff(profile: RepoProfile, env: dict, kb: dict | None = None) -> DiffResult:
    """把源码依赖与环境快照做差，分出阻塞/未知/可选三类。"""
    kb = kb or load_kb()
    apt_installed: dict[str, str] = env.get("apt", {})
    pkg_config: dict[str, str] = env.get("pkg_config", {})
    items = _diff_declared(profile, apt_installed, pkg_config, kb)
    items += _diff_debian(profile, apt_installed)

    order = {"missing": 0, "version_low": 1, "unknown": 2, "optional": 3, "ok": 4}
    items.sort(key=lambda item: (order[item.status], item.name.lower()))

    summary = {
        "required_ok": sum(1 for i in items if i.status == "ok"),
        "missing": sum(1 for i in items if i.status == "missing"),
        "version_low": sum(1 for i in items if i.status == "version_low"),
        "unknown": sum(1 for i in items if i.status == "unknown"),
        "optional": sum(1 for i in items if i.status == "optional"),
        "blocking": sum(1 for i in items if i.status in {"missing", "version_low"}),
        "install_plan": sorted({p for i in items if i.status in {"missing", "version_low"} for p in i.apt}),
    }
    return DiffResult(items=items, summary=summary)


def dump_diff(result: DiffResult, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _installed_text(item: DiffItem) -> str:
    if not item.installed:
        return "未安装"
    return "、".join("%s=%s" % (k, v) for k, v in item.installed.items())


def build_decisions(result: DiffResult) -> list[dict]:
    """为阻塞项与未知项生成决策五元组（动作/证据/理由/预期/结果）。

    初赛只做"计划"这一半：result 固定为 pending，执行结果在复赛由 fixer 回填。
    这样"决策可追溯"不再只是文档里的样例，而是 analyze 的落盘产物。
    """
    decisions: list[dict] = []
    seq = 0
    ts = _now()

    for item in result.items:
        if item.status == "missing":
            for pkg in item.apt:
                seq += 1
                decisions.append(
                    {
                        "seq": seq,
                        "ts": ts,
                        "phase": "plan",
                        "action": "install_package",
                        "target": pkg,
                        "evidence": item.evidence,
                        "rationale": f"{item.name} 声明为必需依赖（{item.source}），环境中未安装 {pkg}",
                        "expected": f"安装 {pkg} 后 {item.name} 的检查通过",
                        "result": "pending",
                    }
                )
            if not item.apt:
                seq += 1
                decisions.append(
                    {
                        "seq": seq,
                        "ts": ts,
                        "phase": "plan",
                        "action": "escalate",
                        "target": item.name,
                        "evidence": item.evidence,
                        "rationale": "必需依赖缺少软件包映射",
                        "expected": "人工补充知识库映射后重新分析",
                        "result": "pending",
                    }
                )
        elif item.status == "version_low":
            for pkg in item.apt or [item.name]:
                seq += 1
                decisions.append(
                    {
                        "seq": seq,
                        "ts": ts,
                        "phase": "plan",
                        "action": "install_package",
                        "target": pkg,
                        "evidence": item.evidence,
                        "rationale": (
                            f"{item.name} 当前版本 {_installed_text(item)}，"
                            f"低于要求的 {item.required_version}"
                        ),
                        "expected": f"{item.name} 版本提升到 >= {item.required_version}",
                        "result": "pending",
                    }
                )
        elif item.status == "unknown":
            seq += 1
            decisions.append(
                {
                    "seq": seq,
                    "ts": ts,
                    "phase": "plan",
                    "action": "escalate",
                    "target": item.name,
                    "evidence": item.evidence,
                    "rationale": "知识库无映射；按规则不猜包名",
                    "expected": "人工确认包名后补充映射，再重新分析",
                    "result": "pending",
                }
            )
    return decisions


def dump_decisions(decisions: list[dict], out: str | Path) -> Path:
    """JSONL：一行一条，追加语义由调用方决定（analyze 每次覆盖本次结果）。"""
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in decisions)
    path.write_text(text, encoding="utf-8")
    return path
