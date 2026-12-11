"""detector 层：源码检测、环境前置检查、源码感知。"""

from .preflight import Detection, PreflightReport, detect_source, inspect_source
from .profile import scan_source

__all__ = ["Detection", "PreflightReport", "detect_source", "inspect_source", "scan_source"]
