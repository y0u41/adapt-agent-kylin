import json
import sys

import adapt_agent.pipeline as pipeline
from adapt_agent.pipeline import AdaptOptions, run_adapt

from test_profiler import make_repo


def test_dry_run_pipeline(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    env = {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "kernel": "5.4.18",
        "apt": {
            "qtbase5-dev": "5.12.12",
            "qtbase5-dev-tools": "5.12.12",
            "qttools5-dev": "5.12.12",
            "qttools5-dev-tools": "5.12.12",
            "zlib1g-dev": "1.2.11",
            "libgcrypt20-dev": "1.8.5",
            "libargon2-dev": "0~20171227",
        },
        "pkg_config": {"Qt5Core": "5.12.12"},
        "toolchain": {},
        "resources": {},
        "warnings": [],
    }
    env_path = tmp_path / "env.json"
    env_path.write_text(json.dumps(env), encoding="utf-8")

    # 在 Windows 上模拟 Linux 工具链存在
    monkeypatch.setattr(pipeline, "which", lambda name: "/usr/bin/%s" % name)

    out = tmp_path / "out"
    rc = run_adapt(
        AdaptOptions(
            src=str(src),
            out=str(out),
            dry_run=True,
            install_deps=False,
            env_replay=str(env_path),
            feature_mode="minimal",
        )
    )
    assert rc == 0
    for name in ("repo-profile.json", "deps-diff.json", "plan.json", "report.md", "state.json"):
        assert (out / name).exists(), name
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["phases"]["preflight"]["status"] == "ok"
    assert state["phases"]["analyze"]["status"] == "ok"
    assert state["phases"]["plan"]["status"] == "ok"
    assert state["phases"]["report"]["status"] == "ok"
    assert state["status"] == "ok"


def test_adapt_refuses_without_bootstrap_manifest(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)

    out = tmp_path / "out"
    rc = run_adapt(
        AdaptOptions(
            src=str(src),
            out=str(out),
            install_deps=False,
            feature_mode="minimal",
        )
    )
    assert rc == 1
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    errors = " ".join(e["error"] for e in state.get("errors", []))
    assert "env-manifest" in errors
    assert not (out / "plan.json").exists()


def test_manifest_gate_reads_bootstrap_and_blocks_not_ready(tmp_path, monkeypatch):
    import pytest

    from adapt_agent.env_manifest import build_manifest, dump_manifest

    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    boot = tmp_path / "bootstrap"
    boot.mkdir()
    dump_manifest(build_manifest(src), boot / "env-manifest.json")

    monkeypatch.setattr(
        "adapt_agent.verify_env.verify",
        lambda *args, **kwargs: {"ok": True, "failures": []},
    )
    opts = AdaptOptions(src=str(src), out=str(tmp_path / "min"))

    (boot / "bootstrap.json").write_text(json.dumps({"ready": True}), encoding="utf-8")
    pipeline.AdaptPipeline(opts)._check_manifest_gate()

    (boot / "bootstrap.json").write_text(json.dumps({"ready": False}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="bootstrap 未通过"):
        pipeline.AdaptPipeline(opts)._check_manifest_gate()


def test_run_capture_returns_partial_output_on_timeout():
    code, out, _ = pipeline._run_capture(
        [sys.executable, "-c", "import time; print('hello', flush=True); time.sleep(5)"],
        timeout=1,
    )
    assert code == 124
    assert "hello" in out
