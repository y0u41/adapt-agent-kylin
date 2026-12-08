from types import SimpleNamespace

from adapt_agent.context import (
    build_diagnosis_context,
    build_plan_context,
    extract_error_excerpt,
    redact,
    request_fields,
)


def test_redact_absolute_paths_and_urls():
    text = "error in /data/work/baseline/src/main.cpp see https://example.org/a?token=1"
    clean, counts = redact(text)
    assert "main.cpp" in clean
    assert "/data/work/baseline" not in clean
    assert "<url>" in clean
    assert counts["absolute_path"] >= 1
    assert counts["url"] == 1


def test_redact_token_email_ip():
    text = "key=abcdefghijklmnopqrstuvwxyz012345 user@example.org 192.168.1.10"
    clean, counts = redact(text)
    assert "abcdefghijklmnopqrstuvwxyz012345" not in clean
    assert "<redacted-token>" in clean
    assert "<email>" in clean
    assert "<ip>" in clean
    assert counts["token"] == 1
    assert counts["email"] == 1
    assert counts["ipv4"] == 1


def test_extract_error_excerpt_prefers_first_error():
    text = "\n".join(
        [
            "line 1",
            "line 2",
            "CMake Error at CMakeLists.txt:12 (find_package):",
            "  Could NOT find Qt5 (missing: Qt5_DIR)",
            "line 5",
            "line 6",
        ]
    )
    excerpt, first = extract_error_excerpt(text, max_lines=4)
    assert first == 3
    assert any("Could NOT find Qt5" in item["text"] for item in excerpt)
    assert all(item["line"] >= 1 for item in excerpt)


def test_plan_context_is_tier1_only():
    profile = SimpleNamespace(
        build_system="cmake",
        find_packages=[
            SimpleNamespace(name="Qt5", required=True),
            SimpleNamespace(name="Minizip", required=False),
        ],
        cmake_options=[{"name": "WITH_XC_KEESHARE"}, {"name": "WITH_XC_YUBIKEY"}],
    )
    diff_result = SimpleNamespace(
        items=[
            SimpleNamespace(name="Minizip", status="missing", installed={}),
            SimpleNamespace(name="Readline", status="unknown", installed={}),
        ]
    )
    rule_plan = SimpleNamespace(
        feature_mode="auto",
        cmake_args=["-DWITH_XC_ALL=ON"],
        install_packages=["libminizip-dev"],
        disabled_features=[],
        confidence=0.7,
    )
    context = build_plan_context(profile, diff_result, rule_plan)
    assert context["task"]["phase"] == "plan"
    assert "Minizip" in context["project"]["optional"]
    assert context["env"]["missing"] == ["Minizip"]
    assert "src" not in str(context)
    fields = request_fields(context)
    assert "project.required" in fields


def test_diagnosis_context_redacts_paths():
    text = "CMake Error at /data/work/baseline/CMakeLists.txt:12\nCould NOT find Qt5"
    context = build_diagnosis_context(
        phase="configure",
        error_text=text,
        options=["WITH_XC_X11"],
        missing_packages=["qtbase5-dev"],
    )
    dump = str(context)
    assert "/data/work/baseline" not in dump
    assert context["env"]["missing_packages"] == ["qtbase5-dev"]
    assert context["error"]["excerpt"]
