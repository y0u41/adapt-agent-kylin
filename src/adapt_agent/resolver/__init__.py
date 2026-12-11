"""resolver 层：依赖映射、确定性修复、安装与计划。"""

from .install import install_dependencies
from .packages import (
    HEADER_PACKAGES,
    LIB_PACKAGES,
    MISSING_DEP_PATTERNS,
    diagnose_build_packages,
    kb_lookup,
)
from .repair import repair_configure

__all__ = [
    "HEADER_PACKAGES",
    "LIB_PACKAGES",
    "MISSING_DEP_PATTERNS",
    "diagnose_build_packages",
    "install_dependencies",
    "kb_lookup",
    "repair_configure",
]
