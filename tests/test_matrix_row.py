import json

from scripts.matrix_row import main


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_matrix_row_appends_profile_and_deb(tmp_path):
    boot = tmp_path / "bootstrap-demo"
    out = tmp_path / "demo"
    summary = tmp_path / "summary.md"
    summary.write_text("| 项目 | bootstrap | adapt | .deb | 安装 | Depends 项 | 画像 |\n", encoding="utf-8")

    _write(boot / "bootstrap.json", {"ready": True})
    _write(
        out / "state.json",
        {
            "status": "ok",
            "deb": {
                "path": "/x/demo_1.0-1kylin1_amd64.deb",
                "fields": {"Depends": "libc6 (>= 2.29), zlib1g"},
            },
        },
    )
    _write(out / "verify.json", {"install_ok": True})
    _write(
        out / "software-profile.json",
        {"completeness_v2": {"core": {"passed": 8, "total": 9}, "gui": {"applicable": False}}},
    )

    code = main([str(boot), str(out), "demo", str(summary), "0", "0"])

    assert code == 0
    row = summary.read_text(encoding="utf-8").splitlines()[-1]
    assert row == "| demo | ok | ok | demo_1.0-1kylin1_amd64.deb | ok | 2 | 核心 8/9 |"


def test_matrix_row_marks_failed_bootstrap(tmp_path):
    boot = tmp_path / "bootstrap-demo"
    out = tmp_path / "demo"
    summary = tmp_path / "summary.md"
    summary.write_text("", encoding="utf-8")
    _write(boot / "bootstrap.json", {"ready": False})
    _write(out / "state.json", {"status": "fail"})

    main([str(boot), str(out), "demo", str(summary), "1", "1"])

    row = summary.read_text(encoding="utf-8").splitlines()[-1]
    assert row == "| demo | fail(1) | fail | - | fail | 0 | - |"
