import json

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
