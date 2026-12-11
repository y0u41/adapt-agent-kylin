from adapt_agent.detector import detect_source, inspect_source


def test_detect_source_cmake(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    detection = detect_source(tmp_path)
    assert detection.supported
    assert detection.build_system == "cmake"
    assert detection.adapter is not None


def test_detect_source_unknown(tmp_path):
    assert detect_source(tmp_path).supported is False


def test_inspect_source_problems(tmp_path, monkeypatch):
    from adapt_agent.detector import preflight

    monkeypatch.setattr(preflight, "which", lambda name: None)
    src = tmp_path / "src"
    src.mkdir()
    report = inspect_source(src, tmp_path)
    assert any("构建系统" in item for item in report.problems)
    assert any("dpkg-deb" in item for item in report.problems)
    assert report.environment["tools"]["cmake"] == ""


def test_inspect_source_ok(tmp_path, monkeypatch):
    from adapt_agent.detector import preflight

    monkeypatch.setattr(preflight, "which", lambda name: "/usr/bin/%s" % name)
    src = tmp_path / "src"
    src.mkdir()
    (src / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    report = inspect_source(src, tmp_path)
    assert report.problems == []
    assert report.detection.build_system == "cmake"
    assert report.environment["tools"]["cmake"] == "/usr/bin/cmake"



def test_unsupported_message_lists_all_registered_adapters(tmp_path, monkeypatch):
    from adapt_agent.buildsystems import supported_text
    from adapt_agent.detector import preflight

    monkeypatch.setattr(preflight, "which", lambda name: None)
    src = tmp_path / "src"
    src.mkdir()
    report = inspect_source(src, tmp_path)

    message = next(item for item in report.problems if "构建系统" in item)
    assert supported_text() in message
    assert "Meson" in message


def test_detect_source_meson(tmp_path):
    (tmp_path / "meson.build").write_text("project('demo', 'c')\n", encoding="utf-8")
    detection = detect_source(tmp_path)
    assert detection.supported
    assert detection.build_system == "meson"
