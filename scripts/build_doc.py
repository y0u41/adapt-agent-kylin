# -*- coding: utf-8 -*-
"""技术方案 Markdown -> Word(.docx) 生成器。

用法：
    python scripts/build_doc.py
    python scripts/build_doc.py docs/方案/技术方案.md docs/方案/技术方案.docx

支持的 Markdown 子集（够写技术方案即可）：
    --- front matter ---       封面信息
    # / ## / ###               一/二/三级标题
    普通段落（首行缩进 2 字符，1.5 倍行距）
    - 项目符号
    | 表格 |（第二行为分隔行）
    ``` 代码块 ```
    ![图 x-y 标题](path)       图片；文件不存在时输出占位框
    <!-- 注释 -->              不会进入 Word
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# ---------------------------------------------------------------- 样式常量

FONT_SONG = "宋体"
FONT_HEI = "黑体"
FONT_KAI = "楷体"
FONT_MONO = "Consolas"
FONT_LATIN = "Times New Roman"

BODY_PT = 12.0        # 小四
H1_PT = 16.0          # 三号
H2_PT = 14.0          # 四号
H3_PT = 12.0
CAPTION_PT = 10.5     # 五号
TABLE_PT = 9.5
CODE_PT = 9.0


# ---------------------------------------------------------------- 基础工具

def set_font(run, ea=FONT_SONG, latin=FONT_LATIN, size=None, bold=None,
             color=None):
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), ea)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(element_pr, fill="F2F2F2"):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element_pr.append(shd)


def add_field(paragraph, instr: str, placeholder: str = ""):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")
    run._r.append(fld_begin)

    run = paragraph.add_run()
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    run._r.append(instr_el)

    run = paragraph.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run._r.append(fld_sep)

    if placeholder:
        paragraph.add_run(placeholder)

    run = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_end)


def add_borders(paragraph, color="BFBFBF", size="6"):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), color)
        pbdr.append(el)
    ppr.append(pbdr)


# ---------------------------------------------------------------- 文档骨架

def setup_document(doc: Document):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(3.5)
    sec.right_margin = Cm(2.5)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.5)
    sec.different_first_page_header_footer = True  # 封面不显示页码

    normal = doc.styles["Normal"]
    normal.font.name = FONT_LATIN
    normal.font.size = Pt(BODY_PT)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_SONG)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(BODY_PT * 2)

    for name, size in (("Heading 1", H1_PT), ("Heading 2", H2_PT),
                       ("Heading 3", H3_PT)):
        st = doc.styles[name]
        st.font.name = FONT_LATIN
        st.font.size = Pt(size)
        st.font.bold = True
        force_black(st)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_HEI)
        st.paragraph_format.first_line_indent = Pt(0)
        st.paragraph_format.space_before = Pt(12 if name == "Heading 1" else 9)
        st.paragraph_format.space_after = Pt(6)
        st.paragraph_format.line_spacing = 1.3
        st.paragraph_format.keep_with_next = True

    # 目录条目样式：不继承 Normal 的 1.5 倍行距与首行缩进
    for name, size, indent, style_id in (("toc 1", BODY_PT, 0, "TOC1"),
                                         ("toc 2", BODY_PT - 1.5, 24, "TOC2")):
        try:
            st = doc.styles[name]
        except KeyError:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        # Word 按 styleId 匹配内置样式，必须显式改成 TOC1/TOC2
        st.element.set(qn("w:styleId"), style_id)
        st.base_style = doc.styles["Normal"]
        st.font.name = FONT_LATIN
        st.font.size = Pt(size)
        st.font.bold = (name == "toc 1")
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_SONG)
        pf = st.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.left_indent = Pt(indent)
        pf.line_spacing = 1.2
        pf.space_before = Pt(3 if name == "toc 1" else 0)
        pf.space_after = Pt(0)

    # 打开文档时自动更新域（目录页码）
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)


def force_black(style):
    """设置纯黑并移除 themeColor，否则 Word 会优先用主题色覆盖。"""
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.find(qn("w:rPr"))
    if rpr is None:
        return
    color = rpr.find(qn("w:color"))
    if color is None:
        return
    for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
        if color.get(qn(attr)) is not None:
            del color.attrib[qn(attr)]


def add_page_number_footer(doc: Document, header_text: str = ""):
    section = doc.sections[0]

    if header_text:
        hp = section.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hp.paragraph_format.first_line_indent = Pt(0)
        hr = hp.add_run(header_text)
        set_font(hr, size=9)
        hr.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
        ppr = hp._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "A6A6A6")
        pbdr.append(bottom)
        ppr.append(pbdr)

    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    add_field(p, "PAGE", "1")
    for run in p.runs:
        set_font(run, size=9)


def parse_front_matter(text: str):
    meta, body = {}, text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = text[m.end():]
    return meta, body


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


# ---------------------------------------------------------------- 封面/目录

def build_cover(doc: Document, meta: dict):
    def line(text, size=BODY_PT, ea=FONT_SONG, bold=False, space_after=6,
             align=WD_ALIGN_PARAGRAPH.CENTER):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        r = p.add_run(text)
        set_font(r, ea=ea, size=size, bold=bold)
        return p

    line("", 12, space_after=0)
    line(meta.get("contest", ""), 14, ea=FONT_HEI, bold=True, space_after=24)

    for _ in range(3):
        line("", 12, space_after=0)

    line(meta.get("title", "").replace("|", "\n"), 24, ea=FONT_HEI, bold=True,
         space_after=10)
    line(meta.get("subtitle", ""), 18, ea=FONT_HEI, space_after=36)

    for _ in range(2):
        line("", 12, space_after=0)

    rows = [
        ("目标软件", meta.get("software", "")),
        ("验证方向", meta.get("direction", "")),
        ("参赛团队", meta.get("team", "")),
        ("团队成员", meta.get("members", "")),
        ("所在单位", meta.get("org", "")),
    ]
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i, (k, v) in enumerate(rows):
        table.columns[0].width = Cm(3.4)
        table.columns[1].width = Cm(8.6)
        c0, c1 = table.rows[i].cells
        c0.width = Cm(3.4)
        c1.width = Cm(8.6)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p0.paragraph_format.first_line_indent = Pt(0)
        r0 = p0.add_run(k + "：")
        set_font(r0, ea=FONT_HEI, size=12)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.first_line_indent = Pt(0)
        r1 = p1.add_run(v)
        set_font(r1, size=12)
        # 下划线效果：给值加下边框
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "808080")
        pbdr.append(bottom)
        p1._p.get_or_add_pPr().append(pbdr)

    for _ in range(4):
        line("", 12, space_after=0)
    line(meta.get("date", ""), 14, ea=FONT_SONG, space_after=0)

    doc.add_page_break()


def build_toc(doc: Document):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("目　　录")
    set_font(r, ea=FONT_HEI, size=H1_PT, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    add_field(p, 'TOC \\o "1-2" \\h \\z \\u',
              "目录将在 Word 中自动生成：全选后按 F9，或右键→更新域")
    for run in p.runs:
        set_font(run, size=BODY_PT)


# ---------------------------------------------------------------- 正文渲染

def add_body_paragraph(doc, text, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    if not indent:
        p.paragraph_format.first_line_indent = Pt(0)
    render_inline(p, text)
    return p


def smart_quotes(text: str) -> str:
    """把成对的 ASCII 双引号换成中文引号，排出来更像正式文档。"""
    out, opening = [], True
    for ch in text:
        if ch == '"':
            out.append("“" if opening else "”")
            opening = not opening
        else:
            out.append(ch)
    return "".join(out)


def render_inline(paragraph, text: str):
    """处理 **加粗** 与 `行内代码`。"""
    tokens = re.split(r"(\*\*.+?\*\*|`.+?`)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = paragraph.add_run(smart_quotes(tok[2:-2]))
            set_font(r, size=BODY_PT, bold=True)
        elif tok.startswith("`") and tok.endswith("`"):
            r = paragraph.add_run(tok[1:-1])
            set_font(r, ea=FONT_SONG, latin=FONT_MONO, size=BODY_PT - 1)
        else:
            r = paragraph.add_run(smart_quotes(tok))
            set_font(r, size=BODY_PT)


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_font(r, ea=FONT_HEI, size=CAPTION_PT)


def add_bullet(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = Pt(BODY_PT * 2)
    pf.first_line_indent = Pt(-BODY_PT)
    r = p.add_run("• ")
    set_font(r, size=BODY_PT)
    render_inline(p, text)


def add_code_block(doc, lines):
    for ln in lines:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Cm(0.8)
        ppr = p._p.get_or_add_pPr()
        shade(ppr, "F5F5F5")
        r = p.add_run(ln if ln else " ")
        set_font(r, ea=FONT_SONG, latin=FONT_MONO, size=CODE_PT)


def _disp_len(text: str) -> int:
    """中文按 2 个字符宽度计，用于估算表格列宽。"""
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in text)


# 每列先保底 1.5 cm，剩余宽度按内容长度分配，避免"序号"这类窄列被挤爆
MIN_COL_CM = 1.5
TOTAL_TABLE_CM = 15.0


def _column_widths(rows, n_cols):
    raw = []
    for j in range(n_cols):
        widest = max((_disp_len(r[j]) if j < len(r) else 0) for r in rows)
        raw.append(min(widest * 0.18 + 0.4, 8.0))

    spare = TOTAL_TABLE_CM - MIN_COL_CM * n_cols
    if spare <= 0:
        return [int(Cm(TOTAL_TABLE_CM / n_cols))] * n_cols

    weight_sum = sum(raw) or 1.0
    widths = [MIN_COL_CM + spare * w / weight_sum for w in raw]
    return [int(Cm(w)) for w in widths]


def add_table(doc, rows, caption=None):
    if caption:
        add_caption(doc, caption)
    n_cols = max(len(r) for r in rows)
    widths = _column_widths(rows, n_cols)

    table = doc.add_table(rows=len(rows), cols=n_cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    for j, w in enumerate(widths):
        table.columns[j].width = w

    for i, row in enumerate(rows):
        # 禁止单行跨页断开
        trpr = table.rows[i]._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        cant.set(qn("w:val"), "true")
        trpr.append(cant)

        for j in range(n_cols):
            cell = table.rows[i].cells[j]
            cell.width = widths[j]
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.alignment = (WD_ALIGN_PARAGRAPH.CENTER if i == 0
                           else WD_ALIGN_PARAGRAPH.LEFT)
            # 除最后一行外都"与下段同页"，避免表格被拆到两页
            if i < len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            txt = row[j] if j < len(row) else ""
            txt = smart_quotes(txt.replace("`", ""))
            r = p.add_run(txt)
            set_font(r, size=TABLE_PT, bold=(i == 0))

        if i == 0:
            trpr = table.rows[0]._tr.get_or_add_trPr()
            th = OxmlElement("w:tblHeader")
            th.set(qn("w:val"), "true")
            trpr.append(th)
            for j in range(n_cols):
                tcpr = table.rows[0].cells[j]._tc.get_or_add_tcPr()
                shade(tcpr, "E8E8E8")

    # 表后留白
    sp = doc.add_paragraph()
    sp.paragraph_format.first_line_indent = Pt(0)
    sp.paragraph_format.space_after = Pt(0)
    r = sp.add_run("")
    set_font(r, size=6)


def add_image(doc, alt, path, base_dir, width_cm=15.0):
    real = (base_dir / path).resolve()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    if real.exists():
        run = p.add_run()
        run.add_picture(str(real), width=Cm(width_cm))
    else:
        p.paragraph_format.space_before = Pt(18)
        p.paragraph_format.space_after = Pt(18)
        add_borders(p)
        r = p.add_run("（此处插入图片）")
        set_font(r, ea=FONT_KAI, size=10.5)
        r.font.color.rgb = RGBColor(0x80, 0x80, 0x80)
    p.paragraph_format.keep_with_next = True
    add_caption(doc, alt)


TABLE_SEP = re.compile(r"^\|[\s:\-|]+\|$")


def render_body(doc: Document, body: str, base_dir: Path):
    lines = body.splitlines()
    i = 0
    pending_caption = None

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        # 空行
        if not stripped:
            i += 1
            continue

        # 代码块
        if stripped.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip("\n"))
                i += 1
            i += 1
            add_code_block(doc, buf)
            continue

        # 表格
        if stripped.startswith("|") and i + 1 < len(lines) \
                and TABLE_SEP.match(lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not TABLE_SEP.match(lines[i].strip()):
                    rows.append(cells)
                i += 1
            add_table(doc, rows, pending_caption)
            pending_caption = None
            continue

        # 图片，可选指定宽度：![图 5-1 说明](assets/x.png){w=11}
        m = re.match(r"^!\[(.*?)\]\((.*?)\)(?:\{w=([\d.]+)\})?$", stripped)
        if m:
            width = float(m.group(3)) if m.group(3) else 15.0
            add_image(doc, m.group(1), m.group(2), base_dir, width)
            pending_caption = None
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            text = m.group(2)
            if level == 1 and text.replace("　", "") == "摘要":
                doc.add_page_break()
                h = doc.add_heading(text, level=1)
                h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                if level == 1 and text.startswith(("参考文献", "附录")):
                    doc.add_page_break()
                doc.add_heading(text, level=level)
            i += 1
            continue

        # 有序列表 1. xxx —— 悬挂缩进，换行与文字对齐
        m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf = p.paragraph_format
            pf.left_indent = Pt(BODY_PT * 2)
            pf.first_line_indent = Pt(-BODY_PT * 1.5)
            render_inline(p, f"{m.group(1)}. {m.group(2)}")
            i += 1
            continue

        # 项目符号
        if stripped.startswith("- "):
            add_bullet(doc, stripped[2:].strip())
            i += 1
            continue

        # 图/表题注（独立成行，后面紧跟表格时先缓存）
        if re.match(r"^(表|图)\s*[0-9A-Z]", stripped):
            pending_caption = stripped
            i += 1
            continue

        # 关键词 / 摘要首段等
        if stripped.startswith("**关键词：**"):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_before = Pt(12)
            render_inline(p, stripped)
            doc.add_page_break()
            i += 1
            continue

        # 参考文献条目
        if re.match(r"^\[\d+\]", stripped):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(24)
            p.paragraph_format.space_after = Pt(3)
            render_inline(p, stripped)
            i += 1
            continue

        # 普通段落
        add_body_paragraph(doc, stripped)
        i += 1

    if pending_caption:
        add_caption(doc, pending_caption)


# ---------------------------------------------------------------- 入口

def main():
    root = Path(__file__).resolve().parent.parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "docs" / "方案" / "技术方案.md"
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".docx")

    text = src.read_text(encoding="utf-8")
    meta, body = parse_front_matter(text)
    body = strip_comments(body)

    doc = Document()
    setup_document(doc)
    add_page_number_footer(doc, meta.get("header", ""))

    build_cover(doc, meta)
    build_toc(doc)
    render_body(doc, body, src.parent)

    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dst))
    print(f"OK  {dst}")
    print(f"    源文件: {src}")


if __name__ == "__main__":
    main()
