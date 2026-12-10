#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 docs/tech.drawio 的视觉规范生成两张流程图源文件。

输出：
    docs/初赛/技术方案/assets/fig-2-1-architecture.drawio
    docs/初赛/技术方案/assets/fig-2-2-state-machine.drawio

之后用 scripts/render_drawio.py 导出同名 PNG。
"""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "初赛" / "技术方案" / "assets"

# 与 docs/tech.drawio 保持一致的形状样式
SHAPE = (
    "rounded=1;whiteSpace=wrap;html=1;roundedPerimeter=1;"
    "align=left;verticalAlign=middle;spacingLeft=10;"
)
ELLIPSE = "ellipse;whiteSpace=wrap;html=1;fillColor=#333333;strokeColor=#333333;"
EDGE = "endArrow=classic;html=1;"


def html_label(lines: list[str]) -> str:
    body = "<br>".join(html.escape(line) for line in lines)
    return (
        '<pre style="font-family: Consolas, &quot;Courier New&quot;, monospace; '
        'font-size: 14px; line-height: 18.9px; margin: 0px; tab-size: 4; '
        'white-space: pre-wrap; background-color: rgb(250, 250, 253); '
        'padding: 8px 0px 10px; color: rgb(32, 32, 32);">'
        "<code>%s</code></pre>" % body
    )


def add_vertex(
    root: ET.Element,
    cell_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    lines: list[str],
    style: str = SHAPE,
) -> None:
    cell = ET.SubElement(
        root,
        "mxCell",
        {
            "id": cell_id,
            "parent": "1",
            "style": style,
            "value": html_label(lines),
            "vertex": "1",
        },
    )
    ET.SubElement(
        cell,
        "mxGeometry",
        {
            "x": str(x),
            "y": str(y),
            "width": str(w),
            "height": str(h),
            "as": "geometry",
        },
    )


def add_edge(
    root: ET.Element,
    cell_id: str,
    source: str,
    target: str,
    label: str = "",
    exit_xy: tuple[float, float] | None = None,
    entry_xy: tuple[float, float] | None = None,
    dashed: bool = False,
) -> None:
    style = EDGE
    if exit_xy:
        style += "exitX=%s;exitY=%s;exitDx=0;exitDy=0;" % exit_xy
    if entry_xy:
        style += "entryX=%s;entryY=%s;entryDx=0;entryDy=0;" % entry_xy
    if dashed:
        style += "dashed=1;"
    cell = ET.SubElement(
        root,
        "mxCell",
        {
            "id": cell_id,
            "parent": "1",
            "style": style,
            "value": label,
            "edge": "1",
            "source": source,
            "target": target,
        },
    )
    ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})


def new_diagram(name: str, page_width: int = 827, page_height: int = 1169):
    mxfile = ET.Element("mxfile", {"host": "adapt-agent", "version": "24.0.0"})
    diagram = ET.SubElement(mxfile, "diagram", {"id": name, "name": name})
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        {
            "dx": "1024",
            "dy": "919",
            "grid": "1",
            "gridSize": "10",
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": str(page_width),
            "pageHeight": str(page_height),
            "math": "0",
            "shadow": "0",
        },
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    return mxfile, root


def architecture() -> ET.Element:
    mxfile, root = new_diagram("architecture", page_width=850, page_height=560)

    add_vertex(
        root,
        "orchestrator",
        200,
        20,
        400,
        90,
        [
            "Orchestrator（状态机）",
            "probe→plan→build→diagnose→repair→verify→report",
            "预算 / 超时 / 人工接管",
        ],
    )
    add_vertex(
        root,
        "perception",
        80,
        150,
        300,
        115,
        [
            "感知层（确定性）",
            "profiler  源码声明",
            "prober    环境事实",
            "differ    差异建模",
        ],
    )
    add_vertex(
        root,
        "decision",
        420,
        150,
        300,
        115,
        [
            "决策层（LLM）",
            "Planner   构建计划",
            "Diagnoser 错误→根因",
            "↑ 只输出结构化动作",
        ],
    )
    add_vertex(
        root,
        "execution",
        80,
        305,
        640,
        95,
        [
            "执行层（确定性 + 白名单）",
            "builder 构建执行",
            "fixer 策略动作 / validator 产物校验",
        ],
    )
    add_vertex(
        root,
        "evidence",
        170,
        440,
        460,
        70,
        [
            "证据层",
            "decision-log.jsonl / report.md / 原始日志",
        ],
    )

    add_edge(root, "e-orch-perc", "orchestrator", "perception", exit_xy=(0.25, 1), entry_xy=(0.5, 0))
    add_edge(root, "e-orch-dec", "orchestrator", "decision", exit_xy=(0.75, 1), entry_xy=(0.5, 0))
    add_edge(root, "e-perc-exec", "perception", "execution", exit_xy=(0.5, 1), entry_xy=(0.33, 0))
    add_edge(root, "e-dec-exec", "decision", "execution", exit_xy=(0.5, 1), entry_xy=(0.67, 0))
    add_edge(root, "e-exec-ev", "execution", "evidence", exit_xy=(0.5, 1), entry_xy=(0.5, 0))
    return mxfile


def state_machine() -> ET.Element:
    mxfile, root = new_diagram("state-machine", page_width=1100, page_height=380)

    y, h, w, gap = 60, 70, 160, 60
    add_vertex(root, "start", 0, y + 26, 18, 18, [""], ELLIPSE)
    add_vertex(root, "probe", 35, y, w, h, ["probe", "环境探测"])
    add_vertex(root, "plan", 35 + (w + gap), y, w, h, ["plan（LLM）", "构建计划"])
    add_vertex(root, "build", 35 + 2 * (w + gap), y, w, h, ["build", "编译尝试"])
    add_vertex(root, "verify", 35 + 3 * (w + gap), y, w, h, ["verify", "产物校验"])
    add_vertex(root, "report", 35 + 4 * (w + gap), y, 150, h, ["report", "报告产出"])

    fy = 225
    add_vertex(root, "diagnose", 35 + 2 * (w + gap), fy, w, h, ["diagnose（LLM）", "错误诊断"])
    add_vertex(root, "fix", 35 + 3 * (w + gap), fy, w, h, ["fix", "受控修复（白名单）"])
    add_vertex(root, "escalate", 35 + 4 * (w + gap), fy, 150, h, ["escalate", "带证据上报"])

    add_edge(root, "e-start", "start", "probe", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    add_edge(root, "e-probe-plan", "probe", "plan", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    add_edge(root, "e-plan-build", "plan", "build", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    add_edge(root, "e-build-verify", "build", "verify", "成功", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    add_edge(root, "e-verify-report", "verify", "report", exit_xy=(1, 0.5), entry_xy=(0, 0.5))

    add_edge(root, "e-build-diag", "build", "diagnose", "编译失败", exit_xy=(0.5, 1), entry_xy=(0.5, 0), dashed=True)
    add_edge(root, "e-diag-fix", "diagnose", "fix", "1 动作", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    add_edge(root, "e-fix-build", "fix", "build", "重新构建", exit_xy=(0.5, 0), entry_xy=(0.5, 1), dashed=True)
    add_edge(root, "e-fix-esc", "fix", "escalate", "升级", exit_xy=(1, 0.5), entry_xy=(0, 0.5), dashed=True)
    return mxfile


def write(mxfile: ET.Element, path: Path) -> None:
    ET.indent(mxfile, space="    ")
    path.parent.mkdir(parents=True, exist_ok=True)
    body = ET.tostring(mxfile, encoding="utf-8", xml_declaration=False).decode("utf-8")
    path.write_text(body, encoding="utf-8")
    print("写入:", path.relative_to(ROOT))


def main() -> int:
    write(architecture(), OUT / "fig-2-1-architecture.drawio")
    write(state_machine(), OUT / "fig-2-2-state-machine.drawio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
