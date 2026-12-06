from adapt_agent.differ import diff
from adapt_agent.planner import build_plan
from adapt_agent.profiler import profile_repo

from test_profiler import make_repo


def _env():
    return {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "apt": {"qtbase5-dev": "5.12.12", "qtbase5-dev-tools": "5.12.12"},
        "pkg_config": {"Qt5Core": "5.12.12"},
        "toolchain": {},
    }


def test_minimal_plan_closes_optional_features(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="minimal")
    args = " ".join(plan.cmake_args)
    assert "-DWITH_TESTS=OFF" in args
    assert "-DWITH_XC_DOCS=OFF" in args
    assert "-DWITH_XC_AUTOTYPE=OFF" in args
    assert any(d["option"] == "WITH_XC_AUTOTYPE" for d in plan.disabled_features)
    assert "zlib1g-dev" in plan.install_packages


def test_full_plan_opens_all(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="full")
    assert "-DWITH_XC_ALL=ON" in plan.cmake_args
    assert "WITH_XC_KEESHARE" in plan.enabled_features
    # full 模式应把可选依赖也放进安装计划
    assert "libquazip5-dev" in plan.install_packages


def test_unknown_lowers_confidence(tmp_path):
    repo = make_repo(tmp_path)
    with (repo / "CMakeLists.txt").open("a", encoding="utf-8") as fh:
        fh.write("\nfind_package(NoSuchLib REQUIRED)\n")
    profile = profile_repo(repo)
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="default")
    assert plan.unknown_deps
    assert plan.confidence < 0.9
