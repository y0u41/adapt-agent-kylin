import json
from pathlib import Path

from scripts.install_skill import check, install, main


def test_check_lists_targets(tmp_path):
    results = check(tmp_path, tmp_path / "home")
    assert len(results) == 6
    assert all(item["status"] == "missing" for item in results)


def test_install_copies_skill_and_references(tmp_path):
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    results = install(repo, home, force=False)
    assert any(item["status"] == "installed" for item in results)
    skill = repo / ".opencode" / "skills" / "adapt-agent" / "SKILL.md"
    assert skill.exists()
    assert (repo / ".opencode" / "skills" / "adapt-agent" / "references" / "commands.md").exists()


def test_install_does_not_overwrite_without_force(tmp_path):
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    install(repo, home, force=False)
    skill = repo / ".opencode" / "skills" / "adapt-agent" / "SKILL.md"
    original = skill.read_text(encoding="utf-8")
    skill.write_text("custom", encoding="utf-8")
    install(repo, home, force=False)
    assert skill.read_text(encoding="utf-8") == "custom"
    install(repo, home, force=True)
    assert skill.read_text(encoding="utf-8") == original


def test_cli_install_writes_report(tmp_path, capsys):
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    report = tmp_path / "install-report.json"
    rc = main(
        [
            "--install",
            "--repo",
            str(repo),
            "--home",
            str(home),
            "--report",
            str(report),
        ]
    )
    assert rc == 0
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert len(payload["results"]) == 6
