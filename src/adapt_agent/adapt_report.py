"""复赛适配报告：8 章、数字可追溯、结论带证据路径。

`render_adapt_report` 只做三件事：加载证据、按章节渲染、拼接。
每一章是独立函数，改一章不会影响另一章；黄金测试用归档证据确认逐字输出不变。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .files import load_json as _load_json
from .report_table import table as _table
from .sysinfo import pretty_os as _pretty_os


@dataclass
class _Report:
    out: Path
    repo: dict
    env: dict
    diff: dict
    plan: dict
    artifacts: dict
    software: dict
    verify: dict
    state: dict
    metrics: dict
    llm: dict
    diagnoses: list
    audit_rows: list
    decisions: list = field(default_factory=list)
    identity: dict = field(default_factory=dict)
    completeness: dict = field(default_factory=dict)
    completeness_v2: dict = field(default_factory=dict)
    summary: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    cpu: object = ""
    mem: object = ""
    disk: str = ""
    name: str = "目标软件"
    version: str = ""
    build_system: str = "构建系统"


def _load_audit(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def _load_context(out: str | Path) -> _Report:
    root = Path(out)
    repo = _load_json(root / "repo-profile.json", {})
    env = _load_json(root / "env-snapshot.json", {})
    diff = _load_json(root / "deps-diff.json", {"summary": {}, "items": []})
    plan = _load_json(root / "plan.json", {})
    artifacts = _load_json(root / "artifacts.json", {})
    software = _load_json(root / "software-profile.json", {})
    verify = _load_json(root / "verify.json", {})
    state = _load_json(root / "state.json", {})
    metrics = _load_json(root / "metrics.json", {})
    llm = state.get("llm") or {}

    decisions: list[dict] = []
    log = root / "decision-log.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    decisions.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    identity = software.get("identity", {})
    completeness_v2 = software.get("completeness_v2", {})
    resources = env.get("resources") or {}
    state_env = state.get("environment") or {}
    disk_root = resources.get("disk_root_free_gb")
    disk_data = resources.get("disk_data_free_gb")
    disk = ""
    if disk_root is not None:
        disk = "根 %s GB" % disk_root
        if disk_data is not None:
            disk += " / data %s GB" % disk_data

    return _Report(
        out=root,
        repo=repo,
        env=env,
        diff=diff,
        plan=plan,
        artifacts=artifacts,
        software=software,
        verify=verify,
        state=state,
        metrics=metrics,
        llm=llm,
        diagnoses=state.get("diagnosis") or [],
        audit_rows=_load_audit(root / "audit" / "llm-calls.jsonl"),
        decisions=decisions,
        identity=identity,
        completeness=completeness_v2 or software.get("completeness", {}),
        completeness_v2=completeness_v2,
        summary=diff.get("summary", {}),
        counts=artifacts.get("summary", {}).get("counts", {}),
        cpu=resources.get("cpu_count") or state_env.get("cpu_count") or "",
        mem=resources.get("mem_total_gb") or state_env.get("mem_total") or "",
        disk=disk,
        name=identity.get("name") or Path(state.get("src", "")).name or "目标软件",
        version=identity.get("version") or "",
        build_system=plan.get("build_system") or repo.get("build_system") or "构建系统",
    )


def _completeness_summary(completeness: dict) -> str:
    """画像统计：CLI 项目不把 GUI 字段算进分母。"""
    if not completeness:
        return "未生成"
    core = completeness.get("core") or {}
    gui = completeness.get("gui") or {}
    if not core:
        return "%s/%s（%.0f%%）" % (
            completeness.get("passed", 0),
            completeness.get("total", 0),
            100 * completeness.get("score", 0),
        )
    text = "核心 %s/%s" % (core.get("passed", 0), core.get("total", 0))
    if gui.get("applicable"):
        text += "，GUI %s/%s" % (gui.get("passed", 0), gui.get("total", 0))
    else:
        text += "，GUI 不适用"
    return text


def _cell(value) -> str:
    text = str(value if value is not None else "")
    return text.replace("|", "\\|").replace("\n", " ").strip()


def ch1_summary(r: _Report) -> list[str]:
    return [
        "## 1. 执行摘要\n",
        "本次运行对 `%s` 执行了源码感知、依赖差异分析、依赖处理、%s 配置、编译、"
        "安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。\n"
        % (r.state.get("src", ""), r.build_system),
        _table(
            ["项目", "结果"],
            [
                ["软件", r.identity.get("name", "")],
                ["版本", r.identity.get("version", "")],
                ["构建结果", r.state.get("phases", {}).get("build", {}).get("status", "")],
                ["安装包", r.artifacts.get("deb", "")],
                ["画像完整度", _completeness_summary(r.completeness)],
                ["决策条数", len(r.decisions)],
                [
                    "交互方式",
                    "无 stdin 交互（工具源码静态检查，见 tests/test_no_prompts.py）",
                ],
                ["LLM", ("%s / %s（%s 次调用）" % (r.llm.get("provider", ""), r.llm.get("model", ""), r.llm.get("calls", 0))) if r.llm.get("calls") else "未调用"],
                ["诊断记录", len(r.diagnoses)],
                ["总耗时", "%s s" % r.metrics.get("total_duration_s", "")],
            ],
        ),
    ]


def ch2_environment(r: _Report) -> list[str]:
    env = r.env or {}
    state_env = r.state.get("environment") or {}
    mem_text = r.mem if isinstance(r.mem, str) else ("%s GB" % r.mem if r.mem else "")
    env_rows = [
        ["OS", _pretty_os(env.get("os_release") or state_env.get("os_release", ""))],
        ["内核", env.get("kernel") or state_env.get("kernel", "")],
        ["架构", env.get("arch") or state_env.get("arch", "")],
        ["CPU", "%s 核" % r.cpu if r.cpu else ""],
        ["内存", mem_text],
        ["磁盘", r.disk],
    ]
    qt_version = (env.get("pkg_config") or {}).get("Qt5Core", "")
    gui = (r.completeness_v2 or {}).get("gui") or {}
    # 只有确实需要 GUI 的项目才列 Qt；非图形程序装了 Qt 也不代表它依赖 Qt。
    if qt_version and gui.get("applicable"):
        env_rows.append(["Qt5Core", qt_version])
    env_rows.append(["源码 SHA256", r.state.get("source_sha256", "")])
    return [
        "## 2. 目标与环境\n",
        "目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 %s %s 完成"
        "“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。\n"
        % (r.name, r.version),
        _table(["项", "值"], env_rows),
    ]


def ch3_build_config(r: _Report) -> list[str]:
    source_rows = [
        ["构建系统", r.repo.get("build_system", "")],
        ["关键文件", "、".join(r.repo.get("key_files", [])[:8])],
    ]
    if r.repo.get("build_system") == "cmake":
        source_rows.extend(
            [
                ["CMake 最低版本", r.repo.get("cmake_min_version", "")],
                ["find_package 声明", len(r.repo.get("find_packages", []))],
                ["CMake 选项", len(r.repo.get("cmake_options", []))],
            ]
        )
    plan_rows = [
        ["特性模式", r.plan.get("feature_mode", "")],
        ["计划来源", r.plan.get("source", "rule")],
        ["LLM 评审", ("采纳 %s 项" % r.llm.get("adopted", 0)) if r.llm.get("calls") else "未调用"],
        ["启用特性", "、".join(r.plan.get("enabled_features", [])) or "（默认）"],
        ["关闭特性", "、".join(d.get("option", "") for d in r.plan.get("disabled_features", [])) or "（无）"],
        ["置信度", r.plan.get("confidence", "")],
    ]
    if r.plan.get("generator"):
        plan_rows.insert(3, ["生成器", r.plan.get("generator")])
    if r.plan.get("build_type"):
        plan_rows.insert(4, ["构建类型", r.plan.get("build_type")])
    if r.plan.get("cmake_args"):
        build_system_name = r.plan.get("build_system") or r.repo.get("build_system")
        args_label = "CMake 参数" if build_system_name == "cmake" else "构建参数"
        plan_rows.insert(5, [args_label, " ".join(r.plan.get("cmake_args", []))])
    return [
        "## 3. 源码与构建配置\n",
        _table(["项", "值"], source_rows),
        "构建计划（`plan.json`）：\n",
        _table(["项", "值"], plan_rows),
    ]


def ch4_dependencies(r: _Report) -> list[str]:
    rows = [
        [
            item.get("name", ""),
            item.get("status", ""),
            "、".join(item.get("apt", [])) or "-",
            item.get("evidence", ""),
        ]
        for item in r.diff.get("items", [])
    ]
    drows = [
        [
            d.get("seq", ""),
            d.get("phase", ""),
            d.get("action", ""),
            d.get("target", ""),
            d.get("expected", ""),
            d.get("result", ""),
        ]
        for d in r.decisions
    ]
    arows = [
        [
            row.get("call_id", ""),
            row.get("phase", ""),
            row.get("model", ""),
            row.get("status", ""),
            row.get("latency_ms", ""),
            "是" if row.get("fallback") else "否",
        ]
        for row in r.audit_rows
    ]
    return [
        "## 4. 依赖差异与处理\n",
        "汇总：必需满足 %s，缺失 %s，版本偏低 %s，未知 %s，可选 %s，阻塞 %s。\n"
        % (
            r.summary.get("required_ok", 0),
            r.summary.get("missing", 0),
            r.summary.get("version_low", 0),
            r.summary.get("unknown", 0),
            r.summary.get("optional", 0),
            r.summary.get("blocking", 0),
        ),
        _table(["依赖", "状态", "apt 包", "证据"], rows),
        "\n决策五元组（`decision-log.jsonl`）：\n",
        _table(["#", "阶段", "动作", "目标", "预期", "结果"], drows),
        "\nLLM 调用（`audit/llm-calls.jsonl`）：\n",
        _table(["调用", "阶段", "模型", "状态", "耗时(ms)", "回退"], arows),
    ]


def ch5_package(r: _Report) -> list[str]:
    phase_rows = [
        [
            name,
            info.get("status", ""),
            info.get("exit_code", ""),
            info.get("duration_s", ""),
            info.get("log", ""),
        ]
        for name, info in r.state.get("phases", {}).items()
    ]
    deb = r.artifacts.get("deb", "")
    fields: dict[str, object] = (r.verify.get("deb_fields", {}) or {}) if deb else {}
    deb_meta = r.state.get("deb", {}) or {}
    solver_note = deb_meta.get("depends_method", "")
    if solver_note == "ldd":
        solver_note += "（备用方案，已写 logs/package-deps.log）"
    return [
        "## 5. 编译、安装与打包\n",
        _table(["阶段", "状态", "退出码", "耗时(s)", "日志"], phase_rows),
        "\n`.deb` 信息：\n",
        _table(
            ["字段", "值"],
            [
                ["文件", deb],
                ["SHA256", r.artifacts.get("deb_sha256", "")],
                ["Package", fields.get("Package", "")],
                ["Version", fields.get("Version", "")],
                ["Architecture", fields.get("Architecture", "")],
                ["Depends", fields.get("Depends", "")],
                ["依赖求解", solver_note],
                ["Installed-Size", fields.get("Installed-Size", "")],
                ["文件数", r.artifacts.get("summary", {}).get("total", "")],
            ],
        ),
    ]


def ch6_profile(r: _Report) -> list[str]:
    desktop = r.software.get("desktop", {}).get("entry", {})
    ui = r.software.get("ui", {})
    runtime = r.software.get("runtime", {})
    return [
        "## 6. 产物识别与软件画像\n",
        _table(
            ["产物", "数量", "说明"],
            [
                ["可执行文件", r.counts.get("binaries", 0), "ELF，位于 usr/bin 等"],
                [".desktop", r.counts.get("desktop", 0), "应用菜单入口"],
                ["图标", r.counts.get("icons", 0), "hicolor 主题"],
                ["AppStream", r.counts.get("appdata", 0), "元数据"],
                ["库", r.counts.get("libraries", 0), "运行时库"],
                ["翻译", r.counts.get("translations", 0), ".qm"],
            ],
        ),
        "\n软件画像：\n",
        _table(
            ["要素", "值"],
            [
                ["名称", r.identity.get("name", "")],
                ["标识", r.identity.get("id", "")],
                ["版本", r.identity.get("version", "")],
                ["厂商", r.identity.get("vendor", "")],
                ["许可证", r.identity.get("license", "")],
                ["主页", r.identity.get("homepage", "")],
                ["分类", r.identity.get("categories", "")],
                ["桌面入口", desktop.get("Exec", "")],
                ["图标", desktop.get("Icon", "")],
                ["界面文件", ui.get("files_scanned", 0)],
                ["窗口/对话框", len(ui.get("windows", []))],
                ["动作", len(ui.get("actions", []))],
                ["主窗口菜单", len(ui.get("main_window_actions", {}).get("menus", []))],
                ["运行时库", len(runtime.get("libraries", []))],
                ["缺失库", len(runtime.get("missing", []))],
            ],
        ),
        "\n画像完整度（%s）：\n" % ("core + GUI" if r.completeness_v2 else "15 项"),
        _table(
            ["检查项", "结果"],
            [
                [
                    i.get("name", ""),
                    ("PASS" if i.get("ok") else "MISS") if i.get("applicable", True) else "N/A",
                ]
                for i in r.completeness.get("items", [])
            ],
        ),
    ]


def ch7_verify(r: _Report) -> list[str]:
    verify = r.verify
    return [
        "## 7. 验证与自测\n",
        _table(
            ["检查", "结果", "证据"],
            [
                ["deb 可解析", "PASS" if verify.get("deb_readable") else "FAIL", "verify.json"],
                ["安装冒烟", "PASS" if verify.get("install_ok") else ("SKIP" if verify.get("install_skipped") else "FAIL"), verify.get("install_log", "")],
                ["启动版本", "PASS" if verify.get("version_output") else "SKIP", verify.get("version_output", "")],
                ["desktop 校验", "PASS" if verify.get("desktop_ok") else ("SKIP" if verify.get("desktop_skipped") else "FAIL"), verify.get("desktop_log", "")],
                ["LLM 诊断", ("%s 条" % len(r.diagnoses)) if r.diagnoses else "未触发", "diagnosis/"],
                ["ldd 缺失库", "PASS" if not verify.get("ldd_missing") else "FAIL", "、".join(verify.get("ldd_missing", []))],
            ],
        ),
    ]


def ch8_limits(r: _Report) -> list[str]:
    lines = [
        "## 8. 限制、合规与复现\n",
        "- 软件画像的界面结构来自 `.ui` 与源码静态解析，未启动 GUI 抓运行时控件树；报告已标注 `ui.source=static`。\n",
        "- `.deb` 由暂存树 + `dpkg-deb` 生成，未做签名与仓库发布；依赖字段由 `dpkg-shlibdeps` 或 `ldd` 回退生成。\n",
        "- 构建资源受限（3.8 GB 内存 + swap），默认 `-j2`，OOM 时自动降 `-j1` 并重试。\n",
        "- LLM 若启用，只发送 Tier-1 结构化字段，不发送源码与原始日志；调用审计见 `audit/llm-calls.jsonl`。\n",
    ]
    if r.llm.get("calls"):
        lines.append(
            "- 本次使用的 LLM：%s / `%s`；调用 %s 次，采纳 %s 项，回退 %s 次；脱敏报告见 `audit/redaction-report.json`。\n"
            % (
                r.llm.get("provider", ""),
                r.llm.get("model", ""),
                r.llm.get("calls", 0),
                r.llm.get("adopted", 0),
                r.llm.get("fallback", 0),
            )
        )
    lines.append("- 复现命令：`bash run.sh --src <源码> --out <产物目录> --adapt --yes`。\n")
    escalate_path = r.out / "escalate.json"
    if escalate_path.is_file():
        lines.append("\n### 失败交接（escalate）\n")
        try:
            escalate = json.loads(escalate_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            escalate = {}
        lines.append(
            "- 阶段：`%s`；原因分类：`%s`；摘要：%s\n"
            % (
                escalate.get("phase", ""),
                escalate.get("reason_class", ""),
                escalate.get("summary", ""),
            )
        )
        lines.append("- 下一步：" + "；".join(escalate.get("next_steps", [])[:3]) + "\n")
        lines.append("- 详情见 `escalate.json`（含日志尾部与首个错误行）。\n")
    lines.append("\n### 证据索引\n")
    lines.append(
        _table(
            ["文件", "用途"],
            [
                ["repo-profile.json", "源码感知"],
                ["env-snapshot.json", "环境指纹"],
                ["deps-diff.json", "依赖差异"],
                ["plan.json", "构建计划"],
                ["decision-log.jsonl", "决策五元组"],
                ["audit/llm-calls.jsonl", "LLM 调用审计"],
                ["audit/redaction-report.json", "脱敏规则命中统计"],
                ["diagnosis/", "失败诊断 JSON"],
                ["logs/", "配置/编译/安装/打包日志"],
                ["artifacts.json", "产物识别"],
                ["software-profile.json", "软件画像"],
                ["verify.json", "安装与启动验证"],
                ["metrics.json", "耗时与资源指标"],
            ],
        )
    )
    return lines


CHAPTERS = (ch1_summary, ch2_environment, ch3_build_config, ch4_dependencies, ch5_package, ch6_profile, ch7_verify, ch8_limits)


def render_adapt_report(out: str | Path) -> str:
    report = _load_context(out)
    lines = [
        "# %s 适配报告\n" % report.name,
        "> 由 `adapt-agent` 自动生成；生成时间 %s。\n"
        % datetime.now().astimezone().isoformat(timespec="seconds"),
    ]
    for chapter in CHAPTERS:
        lines.extend(chapter(report))
    return "\n".join(lines)


def write_adapt_report(out: str | Path) -> Path:
    path = Path(out) / "report.md"
    path.write_text(render_adapt_report(out), encoding="utf-8")
    return path
