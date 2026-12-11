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
