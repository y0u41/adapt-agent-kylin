import json

from adapt_agent.bootstrap import BootstrapOptions, run_bootstrap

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
