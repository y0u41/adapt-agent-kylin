from adapt_agent.schemas import (
    normalize_diagnosis,
    normalize_plan_review,
    validate_diagnosis,
    validate_plan_review,
)


def test_normalize_diagnosis_aliases():
    data = {
        "error_class": "missing_system_package",
        "evidence": {"file": "/data/work/src/CMakeLists.txt", "line": 12, "text": "x"},
        "root_cause": "缺少包",
        "actions": {"type": "install", "packages": ["qtbase5-dev"]},
        "confidence": 0.9,
    }
    normalized = normalize_diagnosis(data)
    assert normalized["error_class"] == "E1"
    assert normalized["error_class_name"] == "missing_system_package"
    assert normalized["evidence"][0]["file"] == "CMakeLists.txt"
    assert normalized["actions"][0]["type"] == "install_package"
    assert validate_diagnosis(normalized, set(), {"qtbase5-dev"}) == []


def test_normalize_diagnosis_action_field_and_single_package():
    data = {
        "error_class": "E2",
        "error_class_name": "some_model_name",
        "evidence": [{"file": "CMakeLists.txt", "line": 1, "text": "Could NOT find Minizip"}],
        "root_cause": "缺少 Minizip",
        "actions": [{"action": "install_package", "package": "libminizip-dev"}],
        "confidence": 0.8,
    }
    normalized = normalize_diagnosis(data)
    assert normalized["error_class_name"] == "missing_header_or_library"
    assert normalized["actions"][0]["type"] == "install_package"
    assert normalized["actions"][0]["packages"] == ["libminizip-dev"]


def test_normalize_diagnosis_strips_equals_from_feature():
    data = {
        "error_class": "E4",
        "evidence": [{"file": "CMakeLists.txt", "line": 1, "text": "gcovr not found"}],
        "root_cause": "覆盖率工具缺失",
        "actions": [{"type": "disable_optional_feature", "feature": "WITH_COVERAGE=OFF"}],
        "confidence": 0.8,
    }
    normalized = normalize_diagnosis(data)
    assert normalized["actions"][0]["feature"] == "WITH_COVERAGE"
    assert validate_diagnosis(normalized, {"WITH_COVERAGE"}, set()) == []


def test_normalize_plan_review_accepts_top_level_changes():
    data = {
        "confidence": 0.8,
        "changes": [
            {"action": "install_package", "package": "libminizip-dev", "reason": "x"}
        ],
    }
    normalized = normalize_plan_review(data)
    assert normalized["source"] == "llm"
    assert normalized["llm_review"]["changes"][0]["target"] == "libminizip-dev"


def test_normalize_plan_review_option_value():
    data = {
        "source": "llm",
        "confidence": 0.8,
        "llm_review": {
            "changes": [
                {"action": "set_cmake_option", "option": "WITH_XC_DOCS", "value": "OFF", "reason": "x"}
            ]
        },
    }
    normalized = normalize_plan_review(data)
    assert normalized["llm_review"]["changes"][0]["target"] == "WITH_XC_DOCS=OFF"

OPTIONS = {"WITH_XC_KEESHARE", "WITH_XC_YUBIKEY", "WITH_XC_X11"}
PACKAGES = {"libminizip-dev", "libpcsclite-dev", "qtbase5-dev"}


def test_plan_review_valid():
    data = {
        "source": "llm",
        "confidence": 0.82,
        "llm_review": {
            "changes": [
                {
                    "action": "disable_optional_feature",
                    "target": "WITH_XC_KEESHARE",
                    "reason": "Minizip 不可用",
                }
            ]
        },
    }
    assert validate_plan_review(data, OPTIONS, PACKAGES) == []


def test_plan_review_rejects_unknown_package():
    data = {
        "source": "llm",
        "confidence": 0.8,
        "llm_review": {
            "changes": [
                {"action": "install_package", "target": "evil-package", "reason": "x"}
            ]
        },
    }
    problems = validate_plan_review(data, OPTIONS, PACKAGES)
    assert any("包名不在允许集合" in p for p in problems)


def test_plan_review_rejects_disabling_required_feature():
    data = {
        "source": "llm",
        "confidence": 0.8,
        "llm_review": {
            "changes": [
                {"action": "disable_optional_feature", "target": "WITH_XC_X11", "reason": "x"}
            ]
        },
    }
    problems = validate_plan_review(data, OPTIONS, PACKAGES, required_features={"WITH_XC_X11"})
    assert any("不能关闭必需特性" in p for p in problems)


def test_plan_review_rejects_low_confidence():
    data = {"source": "llm", "confidence": 0.2, "llm_review": {"changes": []}}
    problems = validate_plan_review(data, OPTIONS, PACKAGES)
    assert any("低于阈值" in p for p in problems)


def _diagnosis(**overrides):
    data = {
        "error_class": "E1",
        "error_class_name": "missing_system_package",
        "evidence": [{"file": "CMakeLists.txt", "line": 12, "text": "Could NOT find Qt5"}],
        "root_cause": "缺少 Qt5 开发包",
        "actions": [{"type": "install_package", "packages": ["qtbase5-dev"], "risk": "low"}],
        "confidence": 0.9,
    }
    data.update(overrides)
    return data


def test_diagnosis_valid():
    assert validate_diagnosis(_diagnosis(), OPTIONS, PACKAGES) == []


def test_diagnosis_rejects_absolute_path():
    data = _diagnosis(
        evidence=[{"file": "/data/work/src/CMakeLists.txt", "line": 1, "text": "x"}]
    )
    problems = validate_diagnosis(data, OPTIONS, PACKAGES)
    assert any("只能是文件名" in p for p in problems)


def test_diagnosis_rejects_unknown_action():
    data = _diagnosis(actions=[{"type": "run_shell", "command": "rm -rf /"}])
    problems = validate_diagnosis(data, OPTIONS, PACKAGES)
    assert any("不在白名单" in p for p in problems)


def test_diagnosis_rejects_package_not_in_kb():
    data = _diagnosis(
        actions=[{"type": "install_package", "packages": ["not-a-real-package"]}]
    )
    problems = validate_diagnosis(data, OPTIONS, PACKAGES)
    assert any("包名不在允许集合" in p for p in problems)


def test_diagnosis_requires_exactly_one_action():
    data = _diagnosis(
        actions=[
            {"type": "install_package", "packages": ["qtbase5-dev"]},
            {"type": "escalate", "reason": "x"},
        ]
    )
    problems = validate_diagnosis(data, OPTIONS, PACKAGES)
    assert any("恰好 1 个" in p for p in problems)
