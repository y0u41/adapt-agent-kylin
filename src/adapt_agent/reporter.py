"""证据化报告：把 profile + diff + env 渲染成可审计的 Markdown。

原则：报告里每个结论都能回溯到证据（文件路径 / 命令 / 版本号）。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Sequence

from .differ import DiffResult
from .profiler import RepoProfile

STATUS_LABEL = {
    "ok": "✅ 满足",
    "missing": "❌ 缺失",
    "version_low": "⚠️ 版本偏低",
    "unknown": "❔ 未知映射",
    "optional": "➖ 可选",
}


def _table(headers: "Sequence[str]", rows: "Sequence[Sequence[object]]") -> str:
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


def _os_pretty(os_release: str | None) -> str:
    """os_release 是多行 key=value；优先取 PRETTY_NAME，其次第一行。"""
    for line in (os_release or "").splitlines():
        if line.startswith("PRETTY_NAME="):
            return line.split("=", 1)[1].strip().strip('"')
    first = (os_release or "").splitlines()
    return first[0] if first else "未探测"


def render(profile: RepoProfile, diff_result: DiffResult, env: dict, src: str) -> str:
    s = diff_result.summary
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    repo_name = Path(src).name

    parts: list[str] = []
    parts.append(f"# 适配分析报告：{repo_name}\n")
    parts.append(f"- 生成时间：{now}")
    parts.append(f"- 源码路径：`{src}`")
    parts.append(f"- 构建系统：`{profile.build_system}`")
    parts.append(f"- 目标环境：{_os_pretty(env.get('os_release'))}")
    parts.append(f"- 结论：阻塞项 **{s['blocking']}** 个，未知映射 **{s['unknown']}** 个，可选依赖 {s['optional']} 个\n")

    parts.append("## 1. 概览\n")
    parts.append(
        _table(
            ["指标", "数值"],
            [
                ["find_package 声明数", profile.stats.get("find_package_total", 0)],
                ["其中必需", profile.stats.get("required_total", 0)],
                ["CMake 最低版本", profile.cmake_min_version or "未声明"],
                ["debian 构建依赖", len(profile.debian_build_depends)],
                ["已满足", s["required_ok"]],
                ["缺失", s["missing"]],
                ["版本偏低", s["version_low"]],
                ["未知映射", s["unknown"]],
            ],
        )
    )
    parts.append("")

    parts.append("## 2. 构建系统与关键文件\n")
    parts.append(f"- 构建系统标识文件：{', '.join(f'`{f}`' for f in profile.build_system_files) or '未识别'}")
    parts.append(f"- 关键文件：{', '.join(f'`{f}`' for f in profile.key_files[:10]) or '无'}")
    if profile.cmake_options:
        parts.append("- 可选开关（前 10 个）：")
        for opt in profile.cmake_options[:10]:
            parts.append(f"  - `{opt['name']}` = {opt['default']} — {opt['description']}")
    parts.append("")

    parts.append("## 3. 依赖差异\n")
    rows = []
    for item in diff_result.items:
        rows.append(
            [
                item.name,
                STATUS_LABEL.get(item.status, item.status),
                item.required_version or "-",
                ", ".join(item.apt) or "-",
                ", ".join(f"{k}={v}" for k, v in item.installed.items()) or "-",
                item.evidence,
            ]
        )
    parts.append(_table(["依赖", "状态", "要求版本", "对应软件包", "已装版本", "证据"], rows) if rows else "（无依赖声明）")
    parts.append("")

    parts.append("## 4. 修复建议（按可执行性排序）\n")
    if s["install_plan"]:
        parts.append("```bash")
        parts.append("sudo apt-get install -y " + " ".join(s["install_plan"]))
        parts.append("```")
    else:
        parts.append("- 未发现缺失的发行版软件包。")
    unknown = [i.name for i in diff_result.items if i.status == "unknown"]
    if unknown:
        parts.append(
            f"- 以下依赖缺少映射，需人工确认包名后再处理：{', '.join(f'`{u}`' for u in unknown)}"
        )
    low = [i for i in diff_result.items if i.status == "version_low"]
    for item in low:
        parts.append(
            f"- `{item.name}` 需要 ≥ {item.required_version}，当前 {item.installed}，"
            f"需升级源或从源码构建。"
        )
    optional = [i.name for i in diff_result.items if i.status == "optional"]
    if optional:
        parts.append(f"- 可选依赖未满足（不影响主构建）：{', '.join(f'`{o}`' for o in optional)}")
    parts.append("")

    parts.append("## 5. 环境证据\n")
    resources = env.get("resources") or {}

    def res(key: str, unit: str) -> str:
        value = resources.get(key)
        return f"{value} {unit}" if value not in (None, "") else "未探测"

    parts.append(
        _table(
            ["项目", "值"],
            [
                ["平台", env.get("platform", "unknown")],
                ["内核", env.get("kernel", "unknown")],
                ["会话", env.get("session") or "未探测"],
                ["CPU", res("cpu_count", "核")],
                ["内存", res("mem_total_gb", "GB")],
                ["根分区可用", res("disk_root_free_gb", "GB")],
                ["gcc", env.get("toolchain", {}).get("gcc") or "未安装"],
                ["cmake", env.get("toolchain", {}).get("cmake") or "未安装"],
                ["ninja", env.get("toolchain", {}).get("ninja") or "未安装"],
                ["qmake(Qt)", env.get("toolchain", {}).get("qmake") or "未安装"],
                ["已装软件包数", len(env.get("apt", {}))],
                ["pkg-config 模块数", len(env.get("pkg_config", {}))],
            ],
        )
    )
    if env.get("warnings"):
        parts.append("")
        parts.append("> 探测告警：" + "；".join(str(w) for w in env["warnings"]))
    parts.append("")

    parts.append("## 附录：复现方式\n")
    parts.append("```bash")
    parts.append(f"python -m adapt_agent.cli analyze --src {src} --out artifacts/{repo_name}")
    parts.append("```")
    return "\n".join(parts) + "\n"


def write_report(text: str, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
