from adapt_agent.fixer import FixPlan, apply_plan, plan_fix
from adapt_agent.planner import BuildPlan


def _plan():
    return BuildPlan(
        schema_version=1,
        source="rule",
        feature_mode="auto",
        build_system="cmake",
        generator="Ninja",
        build_type="Release",
        cmake_args=["-DWITH_XC_BROWSER=OFF"],
        install_packages=[],
        enabled_features=["WITH_XC_BROWSER"],
    )


def test_plan_fix_install_package():
    fix = plan_fix({"type": "install_package", "packages": ["qtbase5-dev"]})
    assert fix == FixPlan(kind="install", packages=["qtbase5-dev"])


def test_plan_fix_unknown_raises():
    import pytest

    with pytest.raises(ValueError):
        plan_fix({"type": "run_shell"})


def test_plan_fix_lower_parallelism_clamps():
    assert plan_fix({"type": "lower_parallelism", "jobs": 1}) == FixPlan(kind="jobs", jobs=1)
    assert plan_fix({"type": "lower_parallelism", "jobs": "4"}) == FixPlan(kind="jobs", jobs=4)
    assert plan_fix({"type": "lower_parallelism", "jobs": 0}) == FixPlan(kind="jobs", jobs=1)
    assert plan_fix({"type": "lower_parallelism", "jobs": "bad"}) == FixPlan(kind="jobs", jobs=1)


def test_apply_cmake_option_replaces_existing():
    plan = _plan()
    fix = plan_fix({"type": "set_cmake_option", "option": "WITH_XC_BROWSER", "value": "ON"})
    apply_plan(plan, fix)
    assert plan.cmake_args == ["-DWITH_XC_BROWSER=ON"]


def test_apply_disable_feature():
    plan = _plan()
    fix = plan_fix({"type": "disable_optional_feature", "feature": "WITH_XC_BROWSER"})
    apply_plan(plan, fix, "依赖不满足")
    assert "-DWITH_XC_BROWSER=OFF" in plan.cmake_args
    assert "WITH_XC_BROWSER" not in plan.enabled_features
    assert plan.disabled_features[-1]["option"] == "WITH_XC_BROWSER"
