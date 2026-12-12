"""黄金测试：归档证据能逐字段复现 KeePassXC 的构建计划。"""

import json
from pathlib import Path

from adapt_agent.differ import diff
from adapt_agent.planner import build_plan
from adapt_agent.profiler import FindPackage, RepoProfile

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _profile() -> RepoProfile:
    data = _load("kpxc-profile.json")
    data["find_packages"] = [FindPackage(**item) for item in data["find_packages"]]
    return RepoProfile(**data)


def test_full_plan_matches_archived_kpxc_plan():
    profile = _profile()
    env = _load("kpxc-env.json")

    got = build_plan(profile, diff(profile, env), feature_mode="full").to_dict()

    assert got == _load("kpxc-plan-full.json")


def test_minimal_plan_disables_optional_features():
    profile = _profile()
    env = _load("kpxc-env.json")

    plan = build_plan(profile, diff(profile, env), feature_mode="minimal")

    assert "-DWITH_XC_ALL=ON" not in plan.cmake_args
    assert any(arg.startswith("-DWITH_XC_") and arg.endswith("=OFF") for arg in plan.cmake_args)
