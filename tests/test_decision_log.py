"""决策链：bootstrap 的动作也必须进入 decision-log.jsonl。"""

import json
from types import SimpleNamespace

from adapt_agent.bootstrap import Bootstrap, BootstrapOptions
from adapt_agent.decision_log import load_rows, merge_rows


def _bootstrap(tmp_path, monkeypatch, installed=None, sudo_ok=True, run_ok=True):
    from adapt_agent import bootstrap as boot_module

    src = tmp_path / "src"
    src.mkdir()
    monkeypatch.setattr(boot_module, "which", lambda name: "/usr/bin/%s" % name)
    monkeypatch.setattr(boot_module, "installed_packages", lambda: installed or {})
    monkeypatch.setattr(Bootstrap, "_sudo_ok", lambda self: sudo_ok)
    boot = Bootstrap(BootstrapOptions(src=str(src), out=str(tmp_path / "boot"), profile="full"))
    boot.manifest = {
        "profiles": {"full": {"apt": ["cmake", "libminizip-dev"]}},
    }
    runner_result = SimpleNamespace(
        ok=run_ok, exit_code=0 if run_ok else 1, log="logs/apt-install.log", tail=""
    )
    boot.runner.run = lambda cmd, log_name, **kwargs: runner_result
    return boot


def test_bootstrap_records_skip_when_deps_are_present(tmp_path, monkeypatch):
    boot = _bootstrap(
        tmp_path, monkeypatch, installed={"cmake": "3.16", "libminizip-dev": "1.1"}
    )

    boot.install_packages()

    rows = load_rows(tmp_path / "boot" / "decision-log.jsonl")
    assert len(rows) == 1
    assert rows[0]["action"] == "skip_install"
    assert rows[0]["phase"] == "bootstrap"
    assert rows[0]["result"] == "skipped"
    assert rows[0]["evidence"]
    assert rows[0]["rationale"] and rows[0]["expected"]


def test_bootstrap_records_each_installed_package(tmp_path, monkeypatch):
    boot = _bootstrap(tmp_path, monkeypatch)

    boot.install_packages()

    rows = load_rows(tmp_path / "boot" / "decision-log.jsonl")
    assert [row["target"] for row in rows] == ["cmake", "libminizip-dev"]
    assert all(row["action"] == "install_package" for row in rows)
    assert all(row["result"] == "ok" for row in rows)
    assert all(row["evidence"] == "env-manifest.json#profiles.full.apt + logs/apt-install.log" for row in rows)


def test_adapt_merges_bootstrap_decisions_into_final_log(tmp_path, monkeypatch):
    from adapt_agent.pipeline import AdaptOptions, AdaptPipeline
    from test_pipeline import make_repo

    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)
    boot_dir = tmp_path / "bootstrap"
    boot_dir.mkdir()
    (boot_dir / "decision-log.jsonl").write_text(
        json.dumps(
            {
                "seq": 1,
                "phase": "bootstrap",
                "action": "install_package",
                "target": "libminizip-dev",
                "evidence": "logs/apt-install.log",
                "rationale": "manifest 声明缺失",
                "expected": "安装后检查通过",
                "result": "ok",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    env = {
        "platform": "linux",
        "apt": {},
        "pkg_config": {},
        "toolchain": {},
        "resources": {},
        "warnings": [],
    }
    env_path = tmp_path / "env.json"
    env_path.write_text(json.dumps(env), encoding="utf-8")

    pipe = AdaptPipeline(
        AdaptOptions(
            src=str(src),
            out=str(tmp_path / "out"),
            env_replay=str(env_path),
            feature_mode="minimal",
        )
    )
    pipe.analyze()

    rows = load_rows(tmp_path / "out" / "decision-log.jsonl")
    assert rows
    assert rows[0]["phase"] == "bootstrap"
    assert rows[0]["target"] == "libminizip-dev"


def test_merge_keeps_first_result_and_renumbers():
    old = [{"action": "install_package", "target": "a", "result": "ok", "seq": 9}]
    new = [
        {"action": "install_package", "target": "a", "result": "pending", "seq": 1},
        {"action": "escalate", "target": "b", "result": "pending", "seq": 2},
    ]

    merged = merge_rows(old, new)

    assert len(merged) == 2
    assert merged[0]["result"] == "ok"
    assert [row["seq"] for row in merged] == [1, 2]


def test_eval_metrics_does_not_count_bootstrap_provisioning_as_repair(tmp_path):
    from scripts.eval_metrics import analyze

    run = tmp_path / "run"
    run.mkdir()
    (run / "decision-log.jsonl").write_text(
        "\n".join(
            json.dumps(row)
            for row in (
                {
                    "action": "install_package",
                    "target": "cmake",
                    "phase": "bootstrap",
                    "result": "ok",
                },
                {
                    "action": "install_package",
                    "target": "libminizip-dev",
                    "phase": "plan",
                    "result": "ok",
                },
            )
        )
        + "\n",
        encoding="utf-8",
    )

    assert analyze(run)["repairs"] == 1
