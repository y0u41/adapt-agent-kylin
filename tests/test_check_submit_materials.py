from __future__ import annotations

import json
import zipfile
from pathlib import Path

from scripts import check_submit_materials as csm


def test_final_zip_name_inserts_work_name():
    submit = Path("%s-行则无隅-唐明宇-18748812367-复赛材料" % csm.TOPIC)
    assert csm.final_zip_name(submit) == (
        "%s-Adapt-Agent-行则无隅-唐明宇-18748812367-复赛材料.zip" % csm.TOPIC
    )


def test_final_zip_name_is_idempotent():
    submit = Path("%s-Adapt-Agent-行则无隅-唐明宇-18748812367-复赛材料" % csm.TOPIC)
    assert csm.final_zip_name(submit) == submit.name + ".zip"


def _write_zip(path: Path, files: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr("pkg/" + name, data)


def _base() -> dict[str, bytes]:
    return {
        "README.md": b"# readme",
        "run.sh": b"#!/bin/sh\n",
        "skill/SKILL.md": b"# skill",
        "src/adapt_agent/cli.py": b"# cli",
    }


def _evidence() -> dict[str, bytes]:
    state = {"status": "ok", "deb": {"size": 123, "fields": {"Depends": ", ".join("lib%d" % i for i in range(12))}}}
    verify = {"install_ok": True, "desktop_ok": True, "ldd_missing": []}
    profile = {"completeness_v2": {"core": {"passed": 10, "total": 10}, "gui": {"passed": 5, "total": 5}}}
    decision = {"action": "a", "evidence": "e", "rationale": "r", "expected": "x", "result": "ok"}
    audit = "\n".join(json.dumps({"status": "ok", "fallback": False}) for _ in range(5))
    return {
        "docs/runs/2026-12-14-release/kpxc/state.json": json.dumps(state).encode(),
        "docs/runs/2026-12-14-release/kpxc/verify.json": json.dumps(verify).encode(),
        "docs/runs/2026-12-14-release/kpxc/software-profile.json": json.dumps(profile).encode(),
        "docs/runs/2026-12-14-release/kpxc/decision-log.jsonl": (json.dumps(decision) + "\n").encode(),
        "docs/runs/2026-12-14-release/kpxc/logs/build.log": b"[100%] Built target keepassxc\n# exit: 0\n",
        "docs/runs/2026-12-14-release/kpxc/logs/package-deps.log": b"dpkg-shlibdeps: ...\n",
        "docs/runs/2026-12-14-release/kpxc/logs/install-deb.log": b"Setting up keepassxc\n",
        "docs/runs/2026-12-08-m2/b-minizip-diagnose/audit/llm-calls.jsonl": (audit + "\n").encode(),
    }


def test_inner_zip_without_evidence_is_rejected(tmp_path):
    archive = tmp_path / "submit.zip"
    _write_zip(archive, _base())
    _, problems = csm.check_inner_zip(archive)
    assert any("原始过程证据" in item for item in problems)


def test_inner_zip_with_complete_evidence_passes(tmp_path):
    archive = tmp_path / "submit.zip"
    files = _base()
    files.update(_evidence())
    _write_zip(archive, files)
    ok, problems = csm.check_inner_zip(archive)
    assert problems == []
    joined = "\n".join(ok)
    assert "Depends 12 项" in joined
    assert "核心 10/10 + GUI 5/5" in joined
    assert "5 次真实调用" in joined


def test_inner_zip_with_tampered_state_is_rejected(tmp_path):
    archive = tmp_path / "submit.zip"
    files = _base()
    files.update(_evidence())
    state = {"status": "failed", "deb": {"size": 0, "fields": {}}}
    files["docs/runs/2026-12-14-release/kpxc/state.json"] = json.dumps(state).encode()
    _write_zip(archive, files)
    _, problems = csm.check_inner_zip(archive)
    assert any("state.json 异常" in item for item in problems)


def test_check_reports_missing_video_and_outer_zip(tmp_path, monkeypatch):
    submit = tmp_path / ("%s-行则无隅-唐明宇-18748812367-复赛材料" % csm.TOPIC)
    submit.mkdir()
    archive = submit / "adapt-agent-submit.zip"
    files = _base()
    files.update(_evidence())
    _write_zip(archive, files)
    for name in ("适配报告.pdf", "统一镜像自测.pdf", "答辩.pdf", "答辩.pptx"):
        (submit / name).write_bytes(b"%PDF-1.4 fake")
    monkeypatch.setattr(csm, "ROOT", tmp_path)
    _, problems, videos = csm.check(submit)
    assert videos == []
    assert any("缺少完整运行视频" in item for item in problems)
    assert any(item.startswith("最终整包尚未生成") for item in problems)
    assert not any("原始过程证据" in item for item in problems)


def test_check_passes_with_video_and_fresh_outer_zip(tmp_path, monkeypatch):
    submit = tmp_path / ("%s-行则无隅-唐明宇-18748812367-复赛材料" % csm.TOPIC)
    submit.mkdir()
    archive = submit / "adapt-agent-submit.zip"
    files = _base()
    files.update(_evidence())
    _write_zip(archive, files)
    for name in ("适配报告.pdf", "统一镜像自测.pdf", "答辩.pdf", "答辩.pptx"):
        (submit / name).write_bytes(b"%PDF-1.4 fake")
    (submit / "运行视频_复赛.mp4").write_bytes(b"fake mp4" * 10)
    monkeypatch.setattr(csm, "ROOT", tmp_path)
    target = csm.make_outer_zip(submit)
    assert target.name == csm.final_zip_name(submit)
    import os
    os.utime(target, None)
    ok, problems, videos = csm.check(submit)
    assert problems == []
    assert len(videos) == 1
    assert any("最终整包" in item for item in ok)
