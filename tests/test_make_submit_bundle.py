from __future__ import annotations

import json
import zipfile
from pathlib import Path

from scripts import make_submit_bundle as mb


def _make_tree(root: Path) -> None:
    for rel in mb.WHITELIST_FILES:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# 占位\n", encoding="utf-8")
    for rel in mb.WHITELIST_DIRS:
        path = root / rel / "sample.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("ok\n", encoding="utf-8")
    (root / "docs" / "复赛" / "适配报告.docx").write_bytes(b"x")
    (root / "src" / "__pycache__").mkdir(parents=True, exist_ok=True)
    (root / "src" / "__pycache__" / "a.pyc").write_bytes(b"x")


def test_exclude_patterns():
    assert mb._is_excluded(Path("src/__pycache__/a.pyc"))
    # 运行日志是证据的一部分，现在随提交包一起交付
    assert not mb._is_excluded(Path("docs/runs/x/build.log"))
    assert mb._is_excluded(Path("docs/复赛/适配报告.docx"))
    assert not mb._is_excluded(Path("src/adapt_agent/cli.py"))
    # 本地模型配置含密钥：放在任何白名单目录里都必须被排除
    assert mb._is_excluded(Path("scripts") / ("adapt" + ".env"))
    assert mb._is_excluded(Path("skill/.env"))
    assert mb._is_excluded(Path("docs/.env.local"))


def test_scan_detects_fake_key(tmp_path):
    target = tmp_path / "a.md"
    fake = "sk-" + "a" * 24
    target.write_text("ADAPT_LLM_API_KEY=%s\n" % fake, encoding="utf-8")
    findings = mb.scan(target)
    assert findings
    assert "API key" in findings[0]["label"]


def test_scan_detects_windows_user_path(tmp_path):
    target = tmp_path / "a.md"
    fake = "C:" + chr(92) + "Users" + chr(92) + "someone" + chr(92) + "x.txt"
    target.write_text("见 %s\n" % fake, encoding="utf-8")
    findings = mb.scan(target)
    assert any("绝对路径" in item["label"] for item in findings)


def test_scan_clean_file(tmp_path):
    target = tmp_path / "a.md"
    target.write_text("命令：bash run.sh --src /data/work/baseline\n", encoding="utf-8")
    assert mb.scan(target) == []


def test_build_creates_zip_and_manifest(tmp_path):
    root = tmp_path / "repo"
    _make_tree(root)

    archive, info = mb.build(root, tmp_path / "out", "pkg")

    assert archive.exists()
    assert info["file_count"] == len(mb.collect(root))
    assert info["total_bytes"] > 0

    with zipfile.ZipFile(archive) as zf:
        names = set(zf.namelist())
    assert "pkg/README.md" in names
    assert "pkg/MANIFEST.json" in names
    assert not any("__pycache__" in name for name in names)
    assert not any(name.endswith(".docx") for name in names)


def test_build_aborts_on_secret(tmp_path):
    root = tmp_path / "repo"
    _make_tree(root)
    fake = "token: " + "sk-" + "b" * 24 + "\n"
    (root / "README.md").write_text(fake, encoding="utf-8")

    try:
        mb.build(root, tmp_path / "out", "pkg")
    except SystemExit as exc:
        assert "敏感信息" in str(exc)
    else:
        raise AssertionError("应当在发现密钥时中止")


def test_preview_counts_without_writing(tmp_path):
    root = tmp_path / "repo"
    _make_tree(root)
    files, findings, total = mb.preview(root)
    assert len(files) == len(mb.collect(root))
    assert findings == []
    assert total > 0
    assert not (tmp_path / "out").exists()


def test_preview_reports_secret(tmp_path):
    root = tmp_path / "repo"
    _make_tree(root)
    (root / "run.sh").write_text("export K=" + "sk-" + "c" * 24 + "\n", encoding="utf-8")
    _, findings, _ = mb.preview(root)
    assert findings
    assert "API key" in findings[0]["label"]


def test_manifest_matches_copied_files(tmp_path):
    root = tmp_path / "repo"
    _make_tree(root)
    archive, _ = mb.build(root, tmp_path / "out", "pkg")
    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read("pkg/MANIFEST.json").decode("utf-8"))
    assert manifest["name"] == "pkg"
    paths = {item["path"] for item in manifest["files"]}
    assert "run.sh" in paths
    assert "docs/复赛/sample.txt" in paths
    assert all(len(item["sha256"]) == 64 for item in manifest["files"])
