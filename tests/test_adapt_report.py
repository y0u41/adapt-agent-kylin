from adapt_agent.adapt_report import render_adapt_report


def test_report_uses_project_identity(tmp_path):
    (tmp_path / "software-profile.json").write_text(
        '{"identity": {"name": "myapp", "version": "1.2.3"}}', encoding="utf-8"
    )
    (tmp_path / "state.json").write_text(
        '{"src": "/src/myapp", "phases": {}, "environment": {}}', encoding="utf-8"
    )
    (tmp_path / "plan.json").write_text('{"build_system": "autotools"}', encoding="utf-8")

    text = render_adapt_report(tmp_path)

    assert text.startswith("# myapp 适配报告")
    assert "autotools 配置" in text
    assert "对 myapp 1.2.3 完成" in text
    assert "KeePassXC" not in text


def test_report_shows_dependency_solver_method(tmp_path):
    import json

    (tmp_path / "software-profile.json").write_text(
        json.dumps({"identity": {"name": "demo", "version": "1.0"}}), encoding="utf-8"
    )
    (tmp_path / "state.json").write_text(
        json.dumps(
            {"src": "/src/demo", "phases": {}, "deb": {"depends_method": "ldd"}}
        ),
        encoding="utf-8",
    )
    (tmp_path / "plan.json").write_text('{"build_system": "cmake"}', encoding="utf-8")

    text = render_adapt_report(tmp_path)

    assert "依赖求解" in text
    assert "备用方案" in text
    assert "logs/package-deps.log" in text


def _write_profile(tmp_path, completeness):
    import json

    (tmp_path / "software-profile.json").write_text(
        json.dumps({"identity": {"name": "demo", "version": "1.0"}, "completeness": completeness}),
        encoding="utf-8",
    )
    (tmp_path / "state.json").write_text(
        '{"src": "/src/demo", "phases": {}, "environment": {}}', encoding="utf-8"
    )
    (tmp_path / "plan.json").write_text('{"build_system": "meson"}', encoding="utf-8")


def test_report_marks_gui_fields_na_for_cli_profile(tmp_path):
    completeness = {
        "kind": "cli",
        "score": 0.889,
        "passed": 8,
        "total": 9,
        "core": {"passed": 8, "total": 9},
        "gui": {"applicable": False, "passed": 0, "total": 0},
        "items": [
            {"name": "core.name", "ok": True, "applicable": True},
            {"name": "core.desktop", "ok": False, "applicable": False},
        ],
    }
    _write_profile(tmp_path, completeness)

    text = render_adapt_report(tmp_path)

    assert "核心 8/9，GUI 不适用" in text
    assert "| core.desktop | N/A |" in text


def test_report_summarises_gui_profile(tmp_path):
    completeness = {
        "kind": "gui",
        "score": 1.0,
        "passed": 15,
        "total": 15,
        "core": {"passed": 10, "total": 10},
        "gui": {"applicable": True, "passed": 5, "total": 5},
        "items": [{"name": "gui.icon", "ok": True, "applicable": True}],
    }
    _write_profile(tmp_path, completeness)

    text = render_adapt_report(tmp_path)

    assert "核心 10/10，GUI 5/5" in text


def test_report_omits_cmake_rows_for_meson(tmp_path):
    import json

    (tmp_path / "software-profile.json").write_text(
        json.dumps({"identity": {"name": "libmpdclient", "version": "2.20"}}), encoding="utf-8"
    )
    (tmp_path / "state.json").write_text(
        json.dumps(
            {
                "src": "/src/libmpdclient",
                "phases": {},
                "environment": {"pkg_config": {}},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "plan.json").write_text(
        json.dumps({"build_system": "meson", "feature_mode": "full"}), encoding="utf-8"
    )

    text = render_adapt_report(tmp_path)

    assert "CMake 最低版本" not in text
    assert "CMake 参数" not in text
    assert "构建系统" in text
    assert "Qt5Core" not in text


def test_report_keeps_qt_row_for_gui(tmp_path):
    import json

    (tmp_path / "software-profile.json").write_text(
        json.dumps(
            {
                "identity": {"name": "app", "version": "1.0"},
                "completeness_v2": {"gui": {"applicable": True}},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "state.json").write_text(
        json.dumps({"src": "/src/app", "phases": {}}), encoding="utf-8"
    )
    (tmp_path / "env-snapshot.json").write_text(
        json.dumps({"pkg_config": {"Qt5Core": "5.12.12"}}), encoding="utf-8"
    )
    (tmp_path / "plan.json").write_text(
        json.dumps({"build_system": "cmake", "cmake_args": ["-G", "Ninja"]}), encoding="utf-8"
    )

    text = render_adapt_report(tmp_path)

    assert "Qt5Core" in text
    assert "CMake 参数" in text
    assert "构建参数" not in text


def test_report_uses_arch_from_state_when_snapshot_lacks_it(tmp_path):
    import json

    (tmp_path / "state.json").write_text(
        json.dumps(
            {
                "src": "/src/app",
                "phases": {},
                "environment": {"os_release": "Kylin V10 SP1", "arch": "x86_64"},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "env-snapshot.json").write_text(
        json.dumps({"platform": "linux"}), encoding="utf-8"
    )
    (tmp_path / "plan.json").write_text(
        json.dumps({"build_system": "cmake"}), encoding="utf-8"
    )

    text = render_adapt_report(tmp_path)

    assert "| 架构 | x86_64 |" in text
    assert "| 架构 | linux |" not in text


def test_report_omits_qt_row_for_cli_even_when_qt_installed(tmp_path):
    import json

    (tmp_path / "software-profile.json").write_text(
        json.dumps(
            {
                "identity": {"name": "jq", "version": "1.7.1"},
                "completeness_v2": {"gui": {"applicable": False}},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "state.json").write_text(
        json.dumps({"src": "/src/jq", "phases": {}}), encoding="utf-8"
    )
    (tmp_path / "env-snapshot.json").write_text(
        json.dumps({"pkg_config": {"Qt5Core": "5.12.12"}}), encoding="utf-8"
    )
    (tmp_path / "plan.json").write_text(
        json.dumps({"build_system": "autotools"}), encoding="utf-8"
    )

    text = render_adapt_report(tmp_path)

    assert "Qt5Core" not in text
