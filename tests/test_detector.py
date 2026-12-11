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
    assert any("CMakeLists.txt" in item for item in report.problems)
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
