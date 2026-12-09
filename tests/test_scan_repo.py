from __future__ import annotations

import zipfile

from scripts import scan_repo


def test_scan_text_finds_key(tmp_path):
    target = tmp_path / "a.py"
    target.write_text("k = " + '"' + "sk-" + "z" * 24 + '"', encoding="utf-8")
    hits = scan_repo.scan_text(target, tmp_path)
    assert hits and "API key" in hits[0]


def test_scan_office_finds_key_in_xml(tmp_path):
    target = tmp_path / "deck.docx"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("word/document.xml", "<w:t>" + "sk-" + "y" * 24 + "</w:t>")
    hits = scan_repo.scan_office(target, tmp_path)
    assert hits and "word/document.xml" in hits[0]


def test_scan_office_clean(tmp_path):
    target = tmp_path / "deck.pptx"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("ppt/slides/slide1.xml", "<a:t>正常文本</a:t>")
    assert scan_repo.scan_office(target, tmp_path) == []


def test_iter_files_includes_office_and_skips_cache(tmp_path):
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "a.docx").write_bytes(b"x")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "a.py").write_text("x", encoding="utf-8")
    files = scan_repo.iter_files(root, include_archive=False)
    names = [path.name for path in files]
    assert "a.docx" in names
    assert "a.py" not in names
