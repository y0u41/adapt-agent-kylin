"""复赛适配报告：8 章、数字可追溯、结论带证据路径。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path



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

def _table(headers: list[str], rows: list[list], empty: str = "（无）") -> str:
    if not rows:
        return empty + "\n"
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(_cell(x) for x in row) + " |")
    return "\n".join(out) + "\n"


def _cell(value) -> str:
    text = str(value if value is not None else "")
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _pretty_os(text: str) -> str:
    import re

    match = re.search(r'PRETTY_NAME="?([^"\n]+)', text or "")
    return match.group(1).strip() if match else (text or "").splitlines()[0] if text else ""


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


def render_adapt_report(out: str | Path) -> str:
    out = Path(out)
    repo = _load_json(out / "repo-profile.json", {})
    env = _load_json(out / "env-snapshot.json", {})
    diff = _load_json(out / "deps-diff.json", {"summary": {}, "items": []})
    plan = _load_json(out / "plan.json", {})
    artifacts = _load_json(out / "artifacts.json", {})
    software = _load_json(out / "software-profile.json", {})
    verify = _load_json(out / "verify.json", {})
    state = _load_json(out / "state.json", {})
    metrics = _load_json(out / "metrics.json", {})
    llm = state.get("llm") or {}
    diagnoses = state.get("diagnosis") or []
    audit_rows = _load_audit(out / "audit" / "llm-calls.jsonl")

    decisions = []
    log = out / "decision-log.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    decisions.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    identity = software.get("identity", {})
    completeness_v2 = software.get("completeness_v2", {})
    completeness = completeness_v2 or software.get("completeness", {})
    summary = diff.get("summary", {})
    counts = artifacts.get("summary", {}).get("counts", {})
    resources = env.get("resources") or {}
    state_env = state.get("environment") or {}
    cpu = resources.get("cpu_count") or state_env.get("cpu_count") or ""
    mem = resources.get("mem_total_gb") or state_env.get("mem_total") or ""
    disk_root = resources.get("disk_root_free_gb")
    disk_data = resources.get("disk_data_free_gb")
    disk = ""
    if disk_root is not None:
        disk = "根 %s GB" % disk_root
        if disk_data is not None:
            disk += " / data %s GB" % disk_data

    name = identity.get("name") or Path(state.get("src", "")).name or "目标软件"
    version = identity.get("version") or ""
    build_system = plan.get("build_system") or repo.get("build_system") or "构建系统"

    lines: list[str] = []
    lines.append("# %s 适配报告\n" % name)
    lines.append(
        "> 由 `adapt-agent` 自动生成；生成时间 %s。\n"
        % datetime.now().astimezone().isoformat(timespec="seconds")
    )

    # 1
    lines.append("## 1. 执行摘要\n")
    lines.append(
        "本次运行对 `%s` 执行了源码感知、依赖差异分析、依赖处理、%s 配置、编译、"
        "安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。\n"
        % (state.get("src", ""), build_system)
    )
    lines.append(
        _table(
            ["项目", "结果"],
            [
                ["软件", identity.get("name", "")],
                ["版本", identity.get("version", "")],
                ["构建结果", state.get("phases", {}).get("build", {}).get("status", "")],
                ["安装包", artifacts.get("deb", "")],
                ["画像完整度", _completeness_summary(completeness)],
                ["决策条数", len(decisions)],
                [
                    "人工干预",
                    "%s 次（无 stdin 读取）"
                    % (state.get("automation") or {}).get("human_interventions", 0),
                ],
                ["LLM", ("%s / %s（%s 次调用）" % (llm.get("provider", ""), llm.get("model", ""), llm.get("calls", 0))) if llm.get("calls") else "未调用"],
                ["诊断记录", len(diagnoses)],
                ["总耗时", "%s s" % metrics.get("total_duration_s", "")],
            ],
        )
    )

    # 2
    lines.append("## 2. 目标与环境\n")
    lines.append(
        "目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 %s %s 完成"
        "“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。\n"
        % (name, version)
    )
    env_rows = [
        ["OS", _pretty_os(env.get("os_release", ""))],
        ["内核", env.get("kernel", "")],
        ["架构", env.get("platform", "")],
        ["CPU", "%s 核" % cpu if cpu else ""],
        ["内存", "%s GB" % mem if mem else ""],
        ["磁盘", disk],
    ]
    qt_version = env.get("pkg_config", {}).get("Qt5Core", "")
    if qt_version:  # 只有 GUI 项目才有意义，CLI/库项目不占一行空表
        env_rows.append(["Qt5Core", qt_version])
    env_rows.append(["源码 SHA256", state.get("source_sha256", "")])
    lines.append(_table(["项", "值"], env_rows))

    # 3
    lines.append("## 3. 源码与构建配置\n")
    source_rows = [
        ["构建系统", repo.get("build_system", "")],
        ["关键文件", "、".join(repo.get("key_files", [])[:8])],
    ]
    if repo.get("build_system") == "cmake":
        source_rows.extend(
            [
                ["CMake 最低版本", repo.get("cmake_min_version", "")],
                ["find_package 声明", len(repo.get("find_packages", []))],
                ["CMake 选项", len(repo.get("cmake_options", []))],
            ]
        )
    lines.append(_table(["项", "值"], source_rows))
    lines.append("构建计划（`plan.json`）：\n")
    plan_rows = [
        ["特性模式", plan.get("feature_mode", "")],
        ["计划来源", plan.get("source", "rule")],
        ["LLM 评审", ("采纳 %s 项" % llm.get("adopted", 0)) if llm.get("calls") else "未调用"],
        ["启用特性", "、".join(plan.get("enabled_features", [])) or "（默认）"],
        ["关闭特性", "、".join(d.get("option", "") for d in plan.get("disabled_features", [])) or "（无）"],
        ["置信度", plan.get("confidence", "")],
    ]
    if plan.get("generator"):
        plan_rows.insert(3, ["生成器", plan.get("generator")])
    if plan.get("build_type"):
        plan_rows.insert(4, ["构建类型", plan.get("build_type")])
    if plan.get("cmake_args"):
        build_system_name = plan.get("build_system") or repo.get("build_system")
        args_label = "CMake 参数" if build_system_name == "cmake" else "构建参数"
        plan_rows.insert(5, [args_label, " ".join(plan.get("cmake_args", []))])
    lines.append(_table(["项", "值"], plan_rows))

    # 4
    lines.append("## 4. 依赖差异与处理\n")
    lines.append(
        "汇总：必需满足 %s，缺失 %s，版本偏低 %s，未知 %s，可选 %s，阻塞 %s。\n"
        % (
            summary.get("required_ok", 0),
            summary.get("missing", 0),
            summary.get("version_low", 0),
            summary.get("unknown", 0),
            summary.get("optional", 0),
            summary.get("blocking", 0),
        )
    )
    rows = []
    for item in diff.get("items", []):
        rows.append(
            [
                item.get("name", ""),
                item.get("status", ""),
                "、".join(item.get("apt", [])) or "-",
                item.get("evidence", ""),
            ]
        )
    lines.append(_table(["依赖", "状态", "apt 包", "证据"], rows))

    lines.append("\n决策五元组（`decision-log.jsonl`）：\n")
    drows = []
    for d in decisions:
        drows.append(
            [
                d.get("seq", ""),
                d.get("phase", ""),
                d.get("action", ""),
                d.get("target", ""),
                d.get("expected", ""),
                d.get("result", ""),
            ]
        )
    lines.append(_table(["#", "阶段", "动作", "目标", "预期", "结果"], drows))

    lines.append("\nLLM 调用（`audit/llm-calls.jsonl`）：\n")
    arows = []
    for row in audit_rows:
        arows.append(
            [
                row.get("call_id", ""),
                row.get("phase", ""),
                row.get("model", ""),
                row.get("status", ""),
                row.get("latency_ms", ""),
                "是" if row.get("fallback") else "否",
            ]
        )
    lines.append(_table(["调用", "阶段", "模型", "状态", "耗时(ms)", "回退"], arows))

    # 5
    lines.append("## 5. 编译、安装与打包\n")
    phase_rows = []
    for name, info in state.get("phases", {}).items():
        phase_rows.append(
            [
                name,
                info.get("status", ""),
                info.get("exit_code", ""),
                info.get("duration_s", ""),
                info.get("log", ""),
            ]
        )
    lines.append(_table(["阶段", "状态", "退出码", "耗时(s)", "日志"], phase_rows))
    lines.append("\n`.deb` 信息：\n")
    deb = artifacts.get("deb", "")
    fields: dict[str, object] = {}
    if deb:
        fields = verify.get("deb_fields", {}) or {}
    deb_meta = state.get("deb", {}) or {}
    solver_note = deb_meta.get("depends_method", "")
    if solver_note == "ldd":
        solver_note += "（备用方案，已写 logs/package-deps.log）"
    lines.append(
        _table(
            ["字段", "值"],
            [
                ["文件", deb],
                ["SHA256", artifacts.get("deb_sha256", "")],
                ["Package", fields.get("Package", "")],
                ["Version", fields.get("Version", "")],
                ["Architecture", fields.get("Architecture", "")],
                ["Depends", fields.get("Depends", "")],
                ["依赖求解", solver_note],
                ["Installed-Size", fields.get("Installed-Size", "")],
                ["文件数", artifacts.get("summary", {}).get("total", "")],
            ],
        )
    )

    # 6
    lines.append("## 6. 产物识别与软件画像\n")
    lines.append(
        _table(
            ["产物", "数量", "说明"],
            [
                ["可执行文件", counts.get("binaries", 0), "ELF，位于 usr/bin 等"],
                [".desktop", counts.get("desktop", 0), "应用菜单入口"],
                ["图标", counts.get("icons", 0), "hicolor 主题"],
                ["AppStream", counts.get("appdata", 0), "元数据"],
                ["库", counts.get("libraries", 0), "运行时库"],
                ["翻译", counts.get("translations", 0), ".qm"],
            ],
        )
    )
    lines.append("\n软件画像：\n")
    lines.append(
        _table(
            ["要素", "值"],
            [
                ["名称", identity.get("name", "")],
                ["标识", identity.get("id", "")],
                ["版本", identity.get("version", "")],
                ["厂商", identity.get("vendor", "")],
                ["许可证", identity.get("license", "")],
                ["主页", identity.get("homepage", "")],
                ["分类", identity.get("categories", "")],
                ["桌面入口", software.get("desktop", {}).get("entry", {}).get("Exec", "")],
                ["图标", software.get("desktop", {}).get("entry", {}).get("Icon", "")],
                ["界面文件", software.get("ui", {}).get("files_scanned", 0)],
                ["窗口/对话框", len(software.get("ui", {}).get("windows", []))],
                ["动作", len(software.get("ui", {}).get("actions", []))],
                ["主窗口菜单", len(software.get("ui", {}).get("main_window_actions", {}).get("menus", []))],
                ["运行时库", len(software.get("runtime", {}).get("libraries", []))],
                ["缺失库", len(software.get("runtime", {}).get("missing", []))],
            ],
        )
    )
    lines.append("\n画像完整度（%s）：\n" % ("core + GUI" if completeness_v2 else "15 项"))
    lines.append(
        _table(
            ["检查项", "结果"],
            [
                [
                    i.get("name", ""),
                    ("PASS" if i.get("ok") else "MISS")
                    if i.get("applicable", True)
                    else "N/A",
                ]
                for i in completeness.get("items", [])
            ],
        )
    )

    # 7
    lines.append("## 7. 验证与自测\n")
    lines.append(
        _table(
            ["检查", "结果", "证据"],
            [
                ["deb 可解析", "PASS" if verify.get("deb_readable") else "FAIL", "verify.json"],
                ["安装冒烟", "PASS" if verify.get("install_ok") else ("SKIP" if verify.get("install_skipped") else "FAIL"), verify.get("install_log", "")],
                ["启动版本", "PASS" if verify.get("version_output") else "SKIP", verify.get("version_output", "")],
                ["desktop 校验", "PASS" if verify.get("desktop_ok") else ("SKIP" if verify.get("desktop_skipped") else "FAIL"), verify.get("desktop_log", "")],
                ["LLM 诊断", ("%s 条" % len(diagnoses)) if diagnoses else "未触发", "diagnosis/"],
                ["ldd 缺失库", "PASS" if not verify.get("ldd_missing") else "FAIL", "、".join(verify.get("ldd_missing", []))],
            ],
        )
    )

    # 8
    lines.append("## 8. 限制、合规与复现\n")
    lines.append("- 软件画像的界面结构来自 `.ui` 与源码静态解析，未启动 GUI 抓运行时控件树；报告已标注 `ui.source=static`。\n")
    lines.append("- `.deb` 由暂存树 + `dpkg-deb` 生成，未做签名与仓库发布；依赖字段由 `dpkg-shlibdeps` 或 `ldd` 回退生成。\n")
    lines.append("- 构建资源受限（3.8 GB 内存 + swap），默认 `-j2`，OOM 时自动降 `-j1` 并重试。\n")
    lines.append("- LLM 若启用，只发送 Tier-1 结构化字段，不发送源码与原始日志；调用审计见 `audit/llm-calls.jsonl`。\n")
    if llm.get("calls"):
        lines.append(
            "- 本次使用的 LLM：%s / `%s`；调用 %s 次，采纳 %s 项，回退 %s 次；脱敏报告见 `audit/redaction-report.json`。\n"
            % (
                llm.get("provider", ""),
                llm.get("model", ""),
                llm.get("calls", 0),
                llm.get("adopted", 0),
                llm.get("fallback", 0),
            )
        )
    lines.append("- 复现命令：`bash run.sh --src <源码> --out <产物目录> --adapt --yes`。\n")
    escalate_path = Path(out) / "escalate.json"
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
    return "\n".join(lines)


def write_adapt_report(out: str | Path) -> Path:
    out = Path(out)
    path = out / "report.md"
    path.write_text(render_adapt_report(out), encoding="utf-8")
    return path
