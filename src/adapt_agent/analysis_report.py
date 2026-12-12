"""证据化报告：把 profile + diff + env 渲染成可审计的 Markdown。

原则：报告里每个结论都能回溯到证据（文件路径 / 命令 / 版本号）。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Sequence

from .differ import DiffResult
from .profiler import RepoProfile
from .report_table import table
from functools import partial
from .sysinfo import pretty_os as _os_pretty

_table = partial(table, empty=None)

STATUS_LABEL = {
    "ok": "✅ 满足",
    "missing": "❌ 缺失",
    "version_low": "⚠️ 版本偏低",
    "unknown": "❔ 未知映射",
    "optional": "➖ 可选",
}




def _header(profile: RepoProfile, diff_result: DiffResult, env: dict, src: str) -> list[str]:
    s = diff_result.summary
    return [
        f"# 适配分析报告：{Path(src).name}\n",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 源码路径：`{src}`",
        f"- 构建系统：`{profile.build_system}`",
        f"- 目标环境：{_os_pretty(env.get('os_release'))}",
        f"- 结论：阻塞项 **{s['blocking']}** 个，未知映射 **{s['unknown']}** 个，可选依赖 {s['optional']} 个\n",
    ]


def _overview(profile: RepoProfile, diff_result: DiffResult) -> list[str]:
    s = diff_result.summary
    return [
        "## 1. 概览\n",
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
        ),
        "",
    ]


def _build_files(profile: RepoProfile) -> list[str]:
    parts = [
        "## 2. 构建系统与关键文件\n",
        f"- 构建系统标识文件：{', '.join(f'`{f}`' for f in profile.build_system_files) or '未识别'}",
        f"- 关键文件：{', '.join(f'`{f}`' for f in profile.key_files[:10]) or '无'}",
    ]
    if profile.cmake_options:
        parts.append("- 可选开关（前 10 个）：")
        for opt in profile.cmake_options[:10]:
            parts.append(f"  - `{opt['name']}` = {opt['default']} — {opt['description']}")
    parts.append("")
    return parts


def _dependency_rows(diff_result: DiffResult) -> list[str]:
    rows = [
        [
            item.name,
            STATUS_LABEL.get(item.status, item.status),
            item.required_version or "-",
            ", ".join(item.apt) or "-",
            ", ".join(f"{k}={v}" for k, v in item.installed.items()) or "-",
            item.evidence,
        ]
        for item in diff_result.items
    ]
    return [
        "## 3. 依赖差异\n",
        _table(["依赖", "状态", "要求版本", "对应软件包", "已装版本", "证据"], rows) if rows else "（无依赖声明）",
        "",
    ]


def _suggestions(diff_result: DiffResult) -> list[str]:
    s = diff_result.summary
    parts = ["## 4. 修复建议（按可执行性排序）\n"]
    if s["install_plan"]:
        parts += ["```bash", "sudo apt-get install -y " + " ".join(s["install_plan"]), "```"]
    else:
        parts.append("- 未发现缺失的发行版软件包。")
    unknown = [i.name for i in diff_result.items if i.status == "unknown"]
    if unknown:
        parts.append(
            f"- 以下依赖缺少映射，需人工确认包名后再处理：{', '.join(f'`{u}`' for u in unknown)}"
        )
    for item in (i for i in diff_result.items if i.status == "version_low"):
        parts.append(
            f"- `{item.name}` 需要 ≥ {item.required_version}，当前 {item.installed}，"
            f"需升级源或从源码构建。"
        )
    optional = [i.name for i in diff_result.items if i.status == "optional"]
    if optional:
        parts.append(f"- 可选依赖未满足（不影响主构建）：{', '.join(f'`{o}`' for o in optional)}")
    parts.append("")
    return parts


def _environment(env: dict) -> list[str]:
    resources = env.get("resources") or {}

    def res(key: str, unit: str) -> str:
        value = resources.get(key)
        return f"{value} {unit}" if value not in (None, "") else "未探测"

    parts = [
        "## 5. 环境证据\n",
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
        ),
    ]
    if env.get("warnings"):
        parts += ["", "> 探测告警：" + "；".join(str(w) for w in env["warnings"])]
    parts.append("")
    return parts


def render(profile: RepoProfile, diff_result: DiffResult, env: dict, src: str) -> str:
    parts = _header(profile, diff_result, env, src)
    parts += _overview(profile, diff_result)
    parts += _build_files(profile)
    parts += _dependency_rows(diff_result)
    parts += _suggestions(diff_result)
    parts += _environment(env)
    parts += [
        "## 附录：复现方式\n",
        "```bash",
        f"python -m adapt_agent.cli analyze --src {src} --out artifacts/{Path(src).name}",
        "```",
    ]
    return "\n".join(parts) + "\n"


def write_report(text: str, out: str | Path) -> Path:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
