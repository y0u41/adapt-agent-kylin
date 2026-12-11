import json

from adapt_agent.bootstrap import BootstrapOptions, run_bootstrap, _kysec_note

from test_profiler import make_repo


def _make_repo(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    return make_repo(src)


def test_bootstrap_writes_all_outputs_and_gate(tmp_path):
    src = _make_repo(tmp_path)
    out = tmp_path / "bootstrap"
    rc = run_bootstrap(
        BootstrapOptions(
            src=str(src),
            out=str(out),
            profile="full",
            check_only=True,
            ensure_swap=False,
        )
    )
    for name in (
        "env-manifest.json",
        "verify-env.json",
        "bootstrap.json",
        "env-report.md",
        "state.json",
    ):
        assert (out / name).exists(), name

    bootstrap = json.loads((out / "bootstrap.json").read_text(encoding="utf-8"))
    assert bootstrap["ready"] is (rc == 0)
    assert bootstrap["status"] == ("ok" if rc == 0 else "fail")
    if rc != 0:
        assert bootstrap["failures"]
        # 失败必须带证据交接，不能只留一行错误
        escalate = json.loads((out / "escalate.json").read_text(encoding="utf-8"))
        assert escalate["phase"] == "bootstrap"
        assert escalate["next_steps"]

    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["status"] == bootstrap["status"]
    assert "manifest" in state["phases"]


def test_bootstrap_manifest_hash_matches_state(tmp_path):
    src = _make_repo(tmp_path)
    out = tmp_path / "bootstrap"
    run_bootstrap(
        BootstrapOptions(
            src=str(src),
            out=str(out),
            check_only=True,
            ensure_swap=False,
        )
    )
    manifest = json.loads((out / "env-manifest.json").read_text(encoding="utf-8"))
    bootstrap = json.loads((out / "bootstrap.json").read_text(encoding="utf-8"))
    assert bootstrap["manifest"]["hash"] == manifest["manifest_hash"]
    assert bootstrap["manifest"]["tool_version"] == manifest["tool_version"]


def test_kysec_note_for_autotools(tmp_path, monkeypatch):
    import adapt_agent.bootstrap as bootstrap

    (tmp_path / "configure").write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(
        bootstrap, "which", lambda name: "/usr/bin/getstatus" if name == "getstatus" else None
    )
    monkeypatch.setattr(
        bootstrap,
        "_run",
        lambda cmd, timeout=60: (0, "KySec status: enabled\nexec control : warning", ""),
    )
    assert "setstatus softmode" in _kysec_note(tmp_path)


def test_kysec_note_empty_when_softmode(tmp_path, monkeypatch):
    import adapt_agent.bootstrap as bootstrap

    (tmp_path / "configure").write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(
        bootstrap, "which", lambda name: "/usr/bin/getstatus" if name == "getstatus" else None
    )
    monkeypatch.setattr(bootstrap, "_run", lambda cmd, timeout=60: (0, "KySec status: softmode", ""))
    assert _kysec_note(tmp_path) == ""
