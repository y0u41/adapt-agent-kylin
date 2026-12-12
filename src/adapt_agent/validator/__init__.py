"""validator 层：产物识别、软件画像、安装验收。"""

from .artifacts import collect as collect_stage_artifacts
from .artifacts import software_profile
from .binary import detect_binary_version
from .verify import smoke_test

__all__ = ["collect_stage_artifacts", "software_profile", "detect_binary_version", "smoke_test"]
