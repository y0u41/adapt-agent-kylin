from adapt_agent.differ import diff
from adapt_agent.planner import (
    apply_llm_review,
    build_plan,
    should_llm_review,
)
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


def test_should_llm_review_for_unknown(tmp_path):
    repo = make_repo(tmp_path)
    with (repo / "CMakeLists.txt").open("a", encoding="utf-8") as fh:
        fh.write("\nfind_package(NoSuchLib REQUIRED)\n")
    profile = profile_repo(repo)
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="default")
    assert should_llm_review(plan, result) is True


def test_should_not_llm_review_for_clean_default(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="default")
    plan.unknown_deps = []
    plan.confidence = 0.9
    result.items = []
    assert should_llm_review(plan, result) is False


def test_should_llm_review_for_full_acceptance(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="full")
    assert should_llm_review(plan, result) is True


def test_apply_llm_review_adds_and_disables(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="minimal")
    review = {
        "source": "llm",
        "confidence": 0.83,
        "llm_review": {
            "changes": [
                {
                    "action": "install_package",
                    "target": "libminizip-dev",
                    "reason": "KeeShare 需要",
                },
                {
                    "action": "set_cmake_option",
                    "target": "WITH_XC_DOCS=OFF",
                    "reason": "不需要文档",
                },
            ]
        },
    }
    new_plan, applied = apply_llm_review(plan, review)
    assert new_plan.source == "llm"
    assert new_plan.confidence == 0.83
    assert "libminizip-dev" in new_plan.install_packages
    assert "-DWITH_XC_DOCS=OFF" in new_plan.cmake_args
    assert new_plan.llm_review["changes"][0]["action"] == "install_package"
    assert len(applied) == 2


def test_apply_llm_review_disable_feature_replaces_existing_arg(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    plan = build_plan(profile, result, feature_mode="default")
    plan.cmake_args.append("-DWITH_XC_KEESHARE=ON")
    review = {
        "confidence": 0.8,
        "llm_review": {
            "changes": [
                {
                    "action": "disable_optional_feature",
                    "target": "WITH_XC_KEESHARE",
                    "reason": "minizip 不可用",
                }
            ]
        },
    }
    new_plan, _ = apply_llm_review(plan, review)
    assert "-DWITH_XC_KEESHARE=ON" not in new_plan.cmake_args
    assert "-DWITH_XC_KEESHARE=OFF" in new_plan.cmake_args
