"""配置失败的确定性修复：只做有知识库证据的装包。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import kb as knowledge
from .packages import MISSING_DEP_PATTERNS, kb_lookup

if TYPE_CHECKING:
    from ..pipeline import AdaptPipeline


def repair_configure(pipe: "AdaptPipeline", result, cmake_args: list[str]) -> bool:
    """尝试一轮确定性修复；返回 True 表示参数/依赖已改，应重试。"""
    if pipe.opt.no_rule_repair:
        return False
    if not pipe.opt.install_deps:
        return False
    text = result.tail or ""
    if "gcovr" in text.lower() and any("WITH_COVERAGE" in a for a in cmake_args):
        cmake_args[:] = [a for a in cmake_args if "WITH_COVERAGE" not in a]
        pipe.record_decision(
            "set_cmake_option",
            "WITH_COVERAGE=OFF",
            "configure 缺少 gcovr",
            "关闭覆盖率构建",
        )
        return True

    names: list[str] = []
    for pattern in MISSING_DEP_PATTERNS:
        names.extend(pattern.findall(text))
    packages: list[str] = []
    # 某些项目的内置依赖不走 find_package，用知识库里的错误文本规则兜底。
    for rule in knowledge.load().get("error_rules", []):
        if rule.get("pattern") and rule["pattern"] in text:
            packages.append(rule["package"])
    for name in dict.fromkeys(names):
        entry = kb_lookup(pipe.kb, name)
        if entry:
            packages.extend(entry.get("apt", []))
    packages = sorted(set(packages))
    if not packages:
        return False

    install = pipe.apt_install(packages, "logs/install-repair.log")
    pipe.record_decision(
        "install_package",
        " ".join(packages),
        "configure 报缺少依赖: %s" % "、".join(dict.fromkeys(names)),
        "安装后重新 configure",
        result="ok" if install.ok else "fail",
    )
    return install.ok
