# -*- coding: utf-8 -*-
"""把 G1 实测结果写进技术方案 docx：替换截图、修正行号、补实测数据。

只改内容，不改版式。可重复执行（幂等）。
"""
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "初赛" / "原始截图"
DOCX = ROOT / "docs" / "初赛" / "技术方案" / "技术方案.docx"
ASSETS = ROOT / "docs" / "初赛" / "技术方案" / "assets"


# ---------------------------------------------------------------- 裁剪
def crop(src, box, dst):
    im = Image.open(IMG / src).convert("RGB").crop(box)
    im.save(dst, optimize=True)
    return im.size


def replace_in_paragraph(p, old, new):
    runs = [r for r in p.runs if r.text]
    full = "".join(r.text for r in runs)
    idx = full.find(old)
    if idx < 0:
        return False
    end = idx + len(old)
    pos, placed = 0, False
    for r in runs:
        s, e = pos, pos + len(r.text)
        pos = e
        if e <= idx or s >= end:
            continue
        a = max(s, idx) - s
        b = min(e, end) - s
        txt = r.text
        if not placed:
            r.text = txt[:a] + new + txt[b:]
            placed = True
        else:
            r.text = txt[:a] + txt[b:]
    return True


def replace_everywhere(doc, old, new):
    n = 0
    for p in doc.paragraphs:
        if old in p.text and replace_in_paragraph(p, old, new):
            n += 1
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    if old in p.text and replace_in_paragraph(p, old, new):
                        n += 1
    return n


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)

    # 1) 生成两张证据图
    s1 = crop("8.png", (0, 819, 720, 1224), ASSETS / "fig-5-1-first-failure.png")
    s2 = crop("12.png", (0, 320, 1020, 438), ASSETS / "fig-5-2-configure-ok.png")
    print("crop 5-1", s1, "5-2", s2)

    doc = Document(str(DOCX))

    # 2) 换图（保留原有尺寸/位置）
    shapes = doc.inline_shapes
    for idx, name in ((2, "fig-5-1-first-failure.png"),
                      (3, "fig-5-2-configure-ok.png")):
        blip = shapes[idx]._inline.graphic.graphicData.pic.blipFill.blip
        rid = blip.get(qn("r:embed"))
        doc.part.related_parts[rid]._blob = (ASSETS / name).read_bytes()

    # 3) 图 5-2 改成横条比例（11cm 宽，按 1020x118 计算高度）
    inline = shapes[3]._inline
    cx = int(Cm(11))
    cy = int(cx * 118 / 1020)
    inline.extent.cx, inline.extent.cy = cx, cy
    for ext in inline.findall(".//" + qn("a:ext")):
        ext.set("cx", str(cx))
        ext.set("cy", str(cy))

    # 4) 修正行号
    print("492->479:", replace_everywhere(doc, "CMakeLists.txt:492", "CMakeLists.txt:479"))

    # 5) 补实测数据
    print("耗时:", replace_everywhere(
        doc,
        "从执行到报错耗时【待补】秒，退出码非 0，说明失败发生在依赖检查阶段而非编译阶段。",
        "从执行到报错耗时 6 秒，CMake 在配置阶段即中止并输出 Configuring incomplete, "
        "errors occurred!，未进入编译阶段。"))
    print("构建:", replace_everywhere(
        doc,
        "完整构建结果与耗时：【待补：G2】",
        "完整构建与产物校验在下一阶段完成，本阶段只验证到依赖分析与配置修复。"))
    print("工具链:", replace_everywhere(
        doc, "待补：G1 实测版本",
        "gcc 9.0.3 / cmake 3.16.3 / ninja 1.10.0"))
    print("E-03:", replace_everywhere(
        doc, "CMakeLists.txt:479、“Qt5”、EXIT=1",
        "CMakeLists.txt:479、“Qt5”、Configuring incomplete"))
    print("E-04:", replace_everywhere(
        doc, "-- Configuring done、-- Generating done",
        "-- Generating done、Build files written"))

    # 6) 删掉已完成的占位段
    for p in list(doc.paragraphs):
        if p.text.strip() == "【待补：G1 完成后填写】":
            p._p.getparent().remove(p._p)
            print("已删除占位段")

    # 7) 表 1-1：耗时列改为实测
    t = doc.tables[0]
    replace_in_paragraph(t.rows[0].cells[3].paragraphs[0],
                         "人工耗时（h）", "实测耗时")
    values = ["6 s", "待测", "待测", "待测", "待测"]
    for i, v in enumerate(values, start=1):
        cell = t.rows[i].cells[3]
        p = cell.paragraphs[0]
        if p.runs:
            p.runs[0].text = v
            for extra in p.runs[1:]:
                extra.text = ""
        else:
            p.add_run(v)

    doc.save(str(DOCX))
    print("saved", DOCX)


if __name__ == "__main__":
    main()
