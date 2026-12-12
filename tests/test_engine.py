import json

from adapt_agent.cli import build_parser
from adapt_agent.engine import Engine


class FakeBackend:
    def __init__(self, tmp_path, steps, skip=()):
        self.out_dir = tmp_path
        self._steps = steps
        self._skip = set(skip)
        self.calls = []
        self.finished = False

    def steps(self):
        return self._steps

    def on_start(self):
        self.calls.append("start")

    def should_skip(self, name):
        return name in self._skip

    def on_step_ok(self, name, result):
        self.calls.append("ok:%s" % name)

    def on_failure(self, name, exc):
        self.calls.append("fail:%s" % name)

    def on_finish(self):
        self.finished = True


def test_engine_runs_steps_in_order(tmp_path):
    backend = FakeBackend(
        tmp_path,
        [("a", lambda: None), ("b", lambda: None)],
        skip={"b"},
    )
    assert Engine(backend).run() == 0
    assert backend.calls == ["start", "ok:a"]
    assert backend.finished

    data = json.loads((tmp_path / "engine.json").read_text(encoding="utf-8"))
    assert [s["status"] for s in data["steps"]] == ["ok", "skipped"]


def test_engine_stops_on_failure(tmp_path):
    def boom():
        raise RuntimeError("坏了")

    backend = FakeBackend(tmp_path, [("a", lambda: None), ("b", boom), ("c", lambda: None)])
    assert Engine(backend).run() == 1
    assert backend.calls == ["start", "ok:a", "fail:b"]
    assert not backend.finished

    data = json.loads((tmp_path / "engine.json").read_text(encoding="utf-8"))
    assert data["steps"][-1]["status"] == "fail"
    assert "坏了" in data["steps"][-1]["error"]


def test_cli_engine_defaults_to_next():
    args = build_parser().parse_args(["adapt", "--src", "."])
    assert args.engine == "next"


def test_cli_accepts_engine_next():
    args = build_parser().parse_args(["adapt", "--src", ".", "--engine", "next"])
    assert args.engine == "next"


def test_pipeline_steps_follow_the_phase_order(tmp_path):
    from adapt_agent.pipeline import DRY_RUN_PHASES, PHASES, AdaptOptions, AdaptPipeline
    from test_profiler import make_repo

    src = tmp_path / "src"
    src.mkdir()
    make_repo(src)

    pipe = AdaptPipeline(AdaptOptions(src=str(src), out=str(tmp_path / "out")))
    assert [name for name, _ in pipe.steps()] == list(PHASES)

    pipe.opt.dry_run = True
    assert [name for name, _ in pipe.steps()] == [name for name in PHASES if name in DRY_RUN_PHASES]


def test_removed_legacy_engine_flag_still_runs(tmp_path, monkeypatch, capsys):
    from adapt_agent import pipeline
    from adapt_agent.cli import main

    for name in ("preflight", "analyze", "plan_build"):
        monkeypatch.setattr(pipeline.AdaptPipeline, name, lambda self: None)
    monkeypatch.setattr(pipeline, "report_step", lambda pipe: None)

    src = tmp_path / "src"
    src.mkdir()
    (src / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")

    rc = main(
        [
            "adapt",
            "--src",
            str(src),
            "--out",
            str(tmp_path / "out"),
            "--dry-run",
            "--engine",
            "legacy",
            "--allow-unverified",
        ]
    )

    assert rc == 0
    assert "--engine=legacy 已移除" in capsys.readouterr().err


def test_dry_run_writes_engine_json(tmp_path, monkeypatch):
    from adapt_agent import pipeline
    from adapt_agent.cli import main

    for name in ("preflight", "analyze", "plan_build"):
        monkeypatch.setattr(pipeline.AdaptPipeline, name, lambda self: None)
    monkeypatch.setattr(pipeline, "report_step", lambda pipe: None)

    src = tmp_path / "src"
    src.mkdir()
    (src / "CMakeLists.txt").write_text("project(demo)\n", encoding="utf-8")
    out = tmp_path / "out"

    rc = main(
        [
            "adapt",
            "--src",
            str(src),
            "--out",
            str(out),
            "--dry-run",
            "--engine",
            "next",
            "--allow-unverified",
        ]
    )

    assert rc == 0
    data = json.loads((out / "engine.json").read_text(encoding="utf-8"))
    assert [s["name"] for s in data["steps"]] == ["preflight", "analyze", "plan", "report"]
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["status"] == "ok"
    assert "engine" not in state["options"]
