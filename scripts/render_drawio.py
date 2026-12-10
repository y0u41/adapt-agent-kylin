#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 .drawio 渲染成 PNG（按 docs/tech.drawio 的视觉规范）。

用法：
    python scripts/render_drawio.py docs/初赛/技术方案/assets/fig-2-1-architecture.drawio
    python scripts/render_drawio.py docs/初赛/技术方案/assets/fig-2-2-state-machine.drawio

说明：
- 只支持本仓库流程图用到的子集：圆角矩形/椭圆、直线箭头、虚线、边标签；
- 输出同名 .png，白底，3 倍缩放；
- 复杂 drawio 图（正交路由、容器、分组）请用 draw.io 桌面版导出。
"""

from __future__ import annotations

import html
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SCALE = 3
PAD = 40
BASE_FONT = 14
BASE_LINE = 18.9
INK = "#202020"
STROKE = "#333333"
FILL = "#FAFAFD"

FONT_CANDIDATES = {
    "latin": [
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ],
    "cjk": [
        "C:/Windows/Fonts/msyh.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ],
}


def _font_path(kind: str) -> str:
    for candidate in FONT_CANDIDATES[kind]:
        if Path(candidate).exists():
            return candidate
    raise SystemExit("找不到字体：%s" % kind)


def _fonts(size: int) -> dict:
    return {
        "latin": ImageFont.truetype(_font_path("latin"), size),
        "cjk": ImageFont.truetype(_font_path("cjk"), size),
    }


def _is_cjk(ch: str) -> bool:
    return ord(ch) >= 0x2E80


def _line_width(text: str, fonts: dict) -> float:
    return sum(
        (fonts["cjk"] if _is_cjk(ch) else fonts["latin"]).getlength(ch)
        for ch in text
    )


def _draw_text(draw: ImageDraw.ImageDraw, x: float, y: float, text: str, fonts: dict, fill: str = INK) -> None:
    cursor = x
    for ch in text:
        font = fonts["cjk"] if _is_cjk(ch) else fonts["latin"]
        draw.text((cursor, y), ch, font=font, fill=fill)
        cursor += font.getlength(ch)


def _wrap(text: str, max_width: float, fonts: dict) -> list[str]:
    if _line_width(text, fonts) <= max_width:
        return [text]
    lines: list[str] = []
    current = ""
    for ch in text:
        candidate = current + ch
        if current and _line_width(candidate, fonts) > max_width:
            lines.append(current)
            current = ch
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _plain(value: str) -> list[str]:
    if not value:
        return []
    text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _style(style: str) -> dict:
    out: dict[str, str] = {}
    for part in (style or "").split(";"):
        if "=" in part:
            key, _, value = part.partition("=")
            out[key.strip()] = value.strip()
    return out


def _num(style: dict, key: str, default: float | None = None) -> float | None:
    value = style.get(key)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _parse(path: Path) -> tuple[dict, list[dict]]:
    tree = ET.parse(path)
    root = tree.getroot().find(".//mxGraphModel/root")
    if root is None:
        raise SystemExit("不是有效的 drawio：%s" % path)
    vertices: dict[str, dict] = {}
    edges: list[dict] = []
    for cell in root.findall("mxCell"):
        cid = cell.get("id", "")
        style = _style(cell.get("style", ""))
        if cell.get("vertex") == "1":
            geom = cell.find("mxGeometry")
            if geom is None:
                continue
            vertices[cid] = {
                "id": cid,
                "x": float(geom.get("x", 0)),
                "y": float(geom.get("y", 0)),
                "w": float(geom.get("width", 0)),
                "h": float(geom.get("height", 0)),
                "lines": _plain(cell.get("value", "")),
                "style": style,
            }
        elif cell.get("edge") == "1":
            edges.append(
                {
                    "id": cid,
                    "source": cell.get("source", ""),
                    "target": cell.get("target", ""),
                    "label": " / ".join(_plain(cell.get("value", ""))),
                    "style": style,
                }
            )
    return vertices, edges


def _anchor(vertex: dict, x: float | None, y: float | None) -> tuple[float, float]:
    if x is not None and y is not None:
        return (vertex["x"] + vertex["w"] * x, vertex["y"] + vertex["h"] * y)
    return (vertex["x"] + vertex["w"] / 2, vertex["y"] + vertex["h"] / 2)


def _endpoints(src: dict, dst: dict, style: dict) -> tuple[tuple[float, float], tuple[float, float]]:
    ex, ey = _num(style, "exitX"), _num(style, "exitY")
    nx, ny = _num(style, "entryX"), _num(style, "entryY")
    if ex is not None and ey is not None and nx is not None and ny is not None:
        return _anchor(src, ex, ey), _anchor(dst, nx, ny)

    scx, scy = src["x"] + src["w"] / 2, src["y"] + src["h"] / 2
    dcx, dcy = dst["x"] + dst["w"] / 2, dst["y"] + dst["h"] / 2
    dx, dy = dcx - scx, dcy - scy
    if abs(dx) >= abs(dy):
        if dx >= 0:
            return (src["x"] + src["w"], scy), (dst["x"], dcy)
        return (src["x"], scy), (dst["x"] + dst["w"], dcy)
    if dy >= 0:
        return (scx, src["y"] + src["h"]), (dcx, dst["y"])
    return (scx, src["y"]), (dcx, dst["y"] + dst["h"])


def _dash(draw: ImageDraw.ImageDraw, p1, p2, fill, width, dash=12, gap=8) -> None:
    x1, y1 = p1
    x2, y2 = p2
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    if length <= 0:
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    pos = 0.0
    while pos < length:
        end = min(pos + dash, length)
        draw.line([(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)], fill=fill, width=width)
        pos = end + gap


def _arrow(draw: ImageDraw.ImageDraw, p1, p2, fill, width) -> None:
    draw.line([p1, p2], fill=fill, width=width)
    x1, y1 = p1
    x2, y2 = p2
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 11 * SCALE
    left = (x2 - size * math.cos(angle - 0.4), y2 - size * math.sin(angle - 0.4))
    right = (x2 - size * math.cos(angle + 0.4), y2 - size * math.sin(angle + 0.4))
    draw.polygon([(x2, y2), left, right], fill=fill)


def render(path: Path, out: Path | None = None) -> Path:
    vertices, edges = _parse(path)
    if not vertices:
        raise SystemExit("图中没有节点：%s" % path)

    minx = min(v["x"] for v in vertices.values())
    miny = min(v["y"] for v in vertices.values())
    maxx = max(v["x"] + v["w"] for v in vertices.values())
    maxy = max(v["y"] + v["h"] for v in vertices.values())
    width = (maxx - minx) + PAD * 2
    height = (maxy - miny) + PAD * 2

    def tx(x: float) -> float:
        return (x - minx + PAD) * SCALE

    def ty(y: float) -> float:
        return (y - miny + PAD) * SCALE

    img = Image.new("RGB", (int(width * SCALE), int(height * SCALE)), "white")
    draw = ImageDraw.Draw(img)
    line_fonts = _fonts(int(BASE_FONT * SCALE))
    label_fonts = _fonts(int(12 * SCALE))
    line_h = BASE_LINE * SCALE
    stroke_w = max(1, int(1.2 * SCALE))

    # 先画连线，后画节点，保证节点边缘干净
    pending_labels: list[tuple[float, float, str, bool]] = []
    for edge in edges:
        src = vertices.get(edge["source"])
        dst = vertices.get(edge["target"])
        if not src or not dst:
            continue
        p1, p2 = _endpoints(src, dst, edge["style"])
        p1s, p2s = (tx(p1[0]), ty(p1[1])), (tx(p2[0]), ty(p2[1]))
        if edge["style"].get("dashed") == "1":
            _dash(draw, p1s, p2s, STROKE, stroke_w)
            _arrow(draw, p1s, p2s, STROKE, stroke_w)
        else:
            _arrow(draw, p1s, p2s, STROKE, stroke_w)
        if edge["label"]:
            mx, my = (p1s[0] + p2s[0]) / 2, (p1s[1] + p2s[1]) / 2
            pending_labels.append((mx, my, edge["label"], abs(p2s[0] - p1s[0]) < abs(p2s[1] - p1s[1])))

    # 节点
    for vertex in vertices.values():
        x1, y1 = tx(vertex["x"]), ty(vertex["y"])
        x2, y2 = tx(vertex["x"] + vertex["w"]), ty(vertex["y"] + vertex["h"])
        style = vertex["style"]
        fill = style.get("fillColor", FILL)
        stroke = style.get("strokeColor", STROKE)
        if fill in {"default", "none", ""}:
            fill = FILL
        if stroke in {"default", "none", ""}:
            stroke = STROKE
        if "ellipse" in style:
            draw.ellipse([x1, y1, x2, y2], fill=fill, outline=stroke, width=stroke_w)
            continue
        radius = 10 * SCALE
        draw.rounded_rectangle(
            [x1, y1, x2, y2],
            radius=radius,
            fill=fill,
            outline=stroke,
            width=stroke_w,
        )
        raw_lines = vertex["lines"]
        if not raw_lines:
            continue
        max_width = (x2 - x1) - 24 * SCALE
        lines: list[str] = []
        for line in raw_lines:
            lines.extend(_wrap(line, max_width, line_fonts))
        total = len(lines) * line_h
        cursor_y = y1 + (y2 - y1 - total) / 2
        for line in lines:
            _draw_text(draw, x1 + 12 * SCALE, cursor_y, line, line_fonts)
            cursor_y += line_h

    # 边标签
    for mx, my, text, vertical in pending_labels:
        w = _line_width(text, label_fonts)
        h = 12 * SCALE * 1.35
        bx1, by1 = mx - w / 2 - 4 * SCALE, my - h / 2 - 2 * SCALE
        bx2, by2 = mx + w / 2 + 4 * SCALE, my + h / 2 + 2 * SCALE
        if vertical:
            bx1 += 6 * SCALE
            bx2 += 6 * SCALE
            by1 -= 4 * SCALE
            by2 -= 4 * SCALE
        else:
            by1 -= 6 * SCALE
            by2 -= 6 * SCALE
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=3 * SCALE, fill="white")
        _draw_text(draw, mx - w / 2, my - h / 2, text, label_fonts, STROKE)

    out = out or path.with_suffix(".png")
    img.save(out, "PNG")
    print("输出: %s (%dx%d)" % (out, img.width, img.height))
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print("用法: python scripts/render_drawio.py <file.drawio> [...]")
        return 2
    for item in argv:
        render(Path(item))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
