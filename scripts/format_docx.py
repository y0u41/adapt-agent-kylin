# -*- coding: utf-8 -*-
"""把技术方案 docx 统一成既定排版规格（可重复执行）。

规格（与用户手工调整的前半部分一致）：
    一级标题  黑体 三号(16pt) 加粗，缩进左右 0，段前后 0，行距 1.5
    二级标题  黑体 小三(15pt) 加粗，缩进左右 0，段前后 0，行距 1.5
    正文      宋体/Times 四号(14pt)，缩进左右 0，首行 2 字符，段前后 0，行距 1.5
    图片      居中，无缩进，段前后 0
    题注      黑体 五号(10.5pt)，居中，无缩进
    表格      Table Grid，10 pt，表头加粗，无底纹

用法：
    python scripts/format_docx.py docs/方案/技术方案.docx
    python scripts/format_docx.py docs/方案/技术方案.docx --check   # 只检查不修改
"""

import copy
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

# ---------------------------------------------------------------- 常量

H1_PT, H2_PT = 16.0, 15.0
BODY_PT = 14.0
CAP_PT = 10.5
TABLE_PT = 10.0
FONT_HEI = "黑体"
FONT_SONG = "宋体"
FONT_LATIN = "Times New Roman"
BODY_START_TEXT = "摘　要"      # 此段之前是封面与目录，不参与正文排版


# ---------------------------------------------------------------- 工具

def set_run_font(run, ea, size, bold=None):
    run.font.name = ea
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), ea)
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold


def set_indent(paragraph, first_chars=0, font_pt=BODY_PT, left=0, right=0):
    """first_chars：首行缩进的字符数（2 表示 2 字符）。"""
    pf = paragraph.paragraph_format
    pf.left_indent = Pt(left)
    pf.right_indent = Pt(right)
    ppr = paragraph._p.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    for attr in list(ind.attrib):
        del ind.attrib[attr]
    ind.set(qn("w:left"), str(int(left * 20)))
    ind.set(qn("w:right"), str(int(right * 20)))
    if first_chars:
        # w:firstLineChars 以百分之一字符为单位，200 = 2 字符
        ind.set(qn("w:firstLineChars"), str(int(first_chars * 100)))
        ind.set(qn("w:firstLine"), str(int(first_chars * font_pt * 20)))
    else:
        ind.set(qn("w:firstLine"), "0")


def set_spacing(paragraph, before=0, after=0, line=1.5):
    pf = paragraph.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line


def has_drawing(paragraph):
    return bool(paragraph._p.findall(".//" + qn("w:drawing")))


def is_caption(paragraph):
    t = paragraph.text.strip()
    return t.startswith("表 ") or t.startswith("图 ")


def is_code(paragraph):
    """生成器给代码块段落加了浅灰底纹。"""
    ppr = paragraph._p.find(qn("w:pPr"))
    if ppr is None:
        return False
    shd = ppr.find(qn("w:shd"))
    return shd is not None and shd.get(qn("w:fill")) in ("F5F5F5", "F2F2F2")


# ---------------------------------------------------------------- 图片段落拆分

def split_mixed_figure(paragraph):
    """把「正文 + 图片 + 题注」挤在一段的情况拆成三段。返回是否拆分过。"""
    runs = paragraph.runs
    img_positions = [i for i, r in enumerate(runs)
                     if r._element.findall(".//" + qn("w:drawing"))]
    if len(img_positions) != 1:
        return False
    pos = img_positions[0]
    if not runs[:pos] or not runs[pos + 1:]:
        return False

    text_runs, img_run, cap_runs = runs[:pos], runs[pos], runs[pos + 1:]

    img_p_el = OxmlElement("w:p")
    paragraph._p.addnext(img_p_el)
    for r in text_runs:
        pass  # 留在原段

    cap_p_el = OxmlElement("w:p")
    img_p_el.addnext(cap_p_el)

    img_p_el.append(copy.deepcopy(img_run._element))
    for r in cap_runs:
        cap_p_el.append(copy.deepcopy(r._element))

    for r in runs[pos:]:
        r._element.getparent().remove(r._element)

    return True


# ---------------------------------------------------------------- 主流程

def body_paragraphs(doc):
    paras = doc.paragraphs
    start = 0
    for i, p in enumerate(paras):
        if p.style.name == "Heading 1" and p.text.strip() == BODY_START_TEXT:
            start = i
            break
    return paras[start:]


def check(doc):
    issues = []
    for p in body_paragraphs(doc):
        style = p.style.name
        if style.startswith("toc"):
            continue
        if has_drawing(p) and p.text.strip() and not is_caption(p):
            issues.append(f"图片与正文混排：{p.text[:30]}")
        if style in ("Heading 1", "Heading 2"):
            want = H1_PT if style == "Heading 1" else H2_PT
            if any(r.font.size and r.font.size.pt != want for r in p.runs):
                issues.append(f"{style} 字号不符：{p.text[:30]}")
            if p.paragraph_format.line_spacing not in (1.5, None):
                issues.append(f"{style} 行距不符：{p.text[:30]}")
    return issues


def normalize(doc):
    # 1) 先拆开「正文 + 图 + 题注」混排的段落
    for p in list(body_paragraphs(doc)):
        if has_drawing(p) and p.text.strip() and not is_caption(p):
            split_mixed_figure(p)

    # 2) 逐段套规格
    for p in body_paragraphs(doc):
        style = p.style.name
        if style.startswith("toc"):
            continue
        text = p.text.strip()

        if style == "Heading 1":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            set_indent(p, 0, 0, 0, 0)
            set_spacing(p, 0, 0, 1.5)
            for r in p.runs:
                set_run_font(r, FONT_HEI, H1_PT, True)

        elif style == "Heading 2":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            set_indent(p, 0, 0, 0, 0)
            set_spacing(p, 0, 0, 1.5)
            for r in p.runs:
                set_run_font(r, FONT_HEI, H2_PT, True)

        elif is_code(p):
            # 代码/JSON 块：等宽 10pt、单倍行距、左缩进 2 字符、不首行缩进
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            set_indent(p, 0, 0, 20, 0)
            set_spacing(p, 0, 0, 1.0)
            for r in p.runs:
                run_font = r.font.name or "Consolas"
                set_run_font(r, FONT_SONG, 10.0)
                r.font.name = run_font
                rpr = r._element.get_or_add_rPr()
                rfonts = rpr.find(qn("w:rFonts"))
                if rfonts is not None:
                    rfonts.set(qn("w:ascii"), "Consolas")
                    rfonts.set(qn("w:hAnsi"), "Consolas")
                    rfonts.set(qn("w:eastAsia"), FONT_SONG)

        elif has_drawing(p):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_indent(p, 0, 0, 0, 0)
            set_spacing(p, 0, 0, 1.5)
            # 图片与紧随其后的题注保持同页
            p.paragraph_format.keep_with_next = True

        elif is_caption(p):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_indent(p, 0, 0, 0, 0)
            set_spacing(p, 0, 0, 1.5)
            # 表题注与表同页；图题注不要拽着后文一起换页
            p.paragraph_format.keep_with_next = text.startswith("表")
            for r in p.runs:
                set_run_font(r, FONT_HEI, CAP_PT)

        elif not text:
            set_indent(p, 0, 0, 0, 0)
            continue

        elif text.startswith("[") and "]" in text[:5]:
            # 参考文献条目：悬挂缩进，避免第二行顶格
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            ppr = p._p.get_or_add_pPr()
            ind = ppr.find(qn("w:ind"))
            if ind is not None:
                for attr in ("w:firstLineChars", "w:firstLine", "w:hangingChars",
                             "w:hanging", "w:left", "w:leftChars"):
                    if ind.get(qn(attr)) is not None:
                        del ind.attrib[qn(attr)]
            pf = p.paragraph_format
            pf.left_indent = Pt(BODY_PT * 2)
            pf.first_line_indent = Pt(-BODY_PT * 2)
            set_spacing(p, 0, 0, 1.5)
            for r in p.runs:
                r.font.size = Pt(BODY_PT)

        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            set_indent(p, 2, BODY_PT, 0, 0)
            set_spacing(p, 0, 0, 1.5)
            # 去掉手工加的项目符号，与前半部分保持一致
            for r in list(p.runs):
                if r.text.startswith("•"):
                    r.text = r.text.lstrip("•").lstrip()
            for r in p.runs:
                r.font.size = Pt(BODY_PT)

    # 3) 表格：10pt、表头加粗、去底纹
    for t in doc.tables:
        last = len(t.rows) - 1
        for ri, row in enumerate(t.rows):
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(TABLE_PT)
                        if ri == 0:
                            r.font.bold = True
                    # 整表尽量不分页：除最后一行外都与下段同页
                    if ri < last:
                        p.paragraph_format.keep_with_next = True
                tcpr = cell._tc.find(qn("w:tcPr"))
                if tcpr is not None:
                    shd = tcpr.find(qn("w:shd"))
                    if shd is not None:
                        tcpr.remove(shd)


def main():
    path = Path(sys.argv[1])
    only_check = "--check" in sys.argv

    doc = Document(str(path))
    if only_check:
        issues = check(doc)
        for i in issues:
            print("  -", i)
        print(f"问题 {len(issues)} 条")
        return

    normalize(doc)
    doc.save(str(path))
    print(f"OK  {path}")


if __name__ == "__main__":
    main()

