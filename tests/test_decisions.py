from adapt_agent.differ import build_decisions, diff, load_kb
from adapt_agent.profiler import profile_repo

from test_profiler import make_repo

FIELDS = {"action", "evidence", "rationale", "expected", "result"}


def _env(**overrides):
    env = {
        "platform": "linux",
        "os_release": "Kylin V10 SP1",
        "apt": {},
        "pkg_config": {},
        "toolchain": {},
    }
    env["apt"].update(overrides.pop("apt", {}))
    env["pkg_config"].update(overrides.pop("pkg_config", {}))
    env.update(overrides)
    return env


def test_missing_dependency_generates_pending_decision(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    decisions = build_decisions(result)

    zlib = [d for d in decisions if d["target"] == "zlib1g-dev"]
    assert zlib, "缺失依赖应生成安装动作"
    d = zlib[0]
    assert FIELDS <= set(d)
    assert d["action"] == "install_package"
    assert d["result"] == "pending"
    assert d["evidence"] == "CMakeLists.txt [cmake]"
    assert "ZLIB" in d["rationale"]


def test_unknown_mapping_escalates_without_guessing(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    kb = load_kb()
    kb["mappings"] = [m for m in kb["mappings"] if m["find_package"] != "Asciidoctor"]

    result = diff(profile, _env(), kb)
    decisions = build_decisions(result)

    asciidoctor = [d for d in decisions if d["target"] == "Asciidoctor"]
    assert len(asciidoctor) == 1
    assert asciidoctor[0]["action"] == "escalate"
    assert "不猜" in asciidoctor[0]["rationale"]
    # escalate 不应产生任何包安装动作
    assert all(d["action"] != "install_package" for d in asciidoctor)


def test_optional_dependency_has_no_decision(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    decisions = build_decisions(result)
    targets = {d["target"] for d in decisions}
    assert "libquazip5-dev" not in targets


def test_sequence_is_contiguous(tmp_path):
    profile = profile_repo(make_repo(tmp_path))
    result = diff(profile, _env())
    decisions = build_decisions(result)
    assert [d["seq"] for d in decisions] == list(range(1, len(decisions) + 1))
