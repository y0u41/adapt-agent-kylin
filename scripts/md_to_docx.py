#!/usr/bin/env python3
"""把 Markdown 转成可编辑的 Word 文档（.docx）。

只支持本项目文档用到的 Markdown 子集：
标题、段落（含软换行合并）、行内粗体/代码/链接、有序/无序列表、表格、
围栏代码块、引用、分隔线、图片。

用法：
    python scripts/md_to_docx.py docs/复赛/统一镜像自测.md -o docs/复赛/统一镜像自测.docx
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

try:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
except ImportError:  # pragma: no cover - 缺少文档依赖时给出可执行提示
    raise SystemExit("需要 python-docx：pip install -e '.[docs]'")

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
CODE_FONT = "Consolas"
BODY_SIZE = Pt(12)      # 小四
CODE_SIZE = Pt(9.5)
CONTENT_WIDTH_CM = 15.8


# ---------- 低层排版工具 ----------

def _set_font(run, name: str, size=None, bold=None, color=None) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = size
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def _shade(paragraph_or_cell, hex_fill: str) -> None:
    element = paragraph_or_cell._element
    if element.tag.endswith("tc"):
        pr = element.get_or_add_tcPr()
    else:
        pr = element.get_or_add_pPr()
    _append_shd(pr, hex_fill)


def _shade_run(run, hex_fill: str) -> None:
    _append_shd(run._element.get_or_add_rPr(), hex_fill)


def _append_shd(pr, hex_fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pr.append(shd)


def _bottom_border(paragraph) -> None:
    pr = paragraph._element.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "999999")
    borders.append(bottom)
    pr.append(borders)


def _add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    _set_font(run, BODY_FONT, Pt(9))


def _add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    rel_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel_id)
    run = OxmlElement("w:r")
    pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    pr.append(color)
    pr.append(underline)
    run.append(pr)
    text_el = OxmlElement("w:t")
    text_el.text = text
    run.append(text_el)
    link.append(run)
    paragraph._p.append(link)


INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def _add_inline(paragraph, text: str, size=BODY_SIZE, color=None) -> None:
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 4:
            run = paragraph.add_run(chunk[2:-2])
            _set_font(run, BODY_FONT, size, bold=True, color=color)
        elif chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 2:
            run = paragraph.add_run(chunk[1:-1])
            code_size = Pt(size.pt - 1.5) if size is not None else None
            _set_font(run, CODE_FONT, code_size, color=color)
            _shade_run(run, "F2F2F2")
        elif chunk.startswith("[") and "](" in chunk:
            match = re.match(r"\[([^\]]+)\]\(([^)]+)\)", chunk)
            if match:
                _add_hyperlink(paragraph, match.group(1), match.group(2))
            else:
                paragraph.add_run(chunk)
        else:
            run = paragraph.add_run(chunk)
            _set_font(run, BODY_FONT, size, color=color)


CJK_RE = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]")


def _join_lines(lines: list[str]) -> str:
    """把 Markdown 的软换行合并成一段：中文之间不加空格，英文之间加一个空格。"""
    if not lines:
        return ""
    text = lines[0]
    for line in lines[1:]:
        if CJK_RE.search(text[-1:]) or CJK_RE.search(line[:1]):
            text += line
        else:
            text += " " + line
    return text


# ---------- 文档骨架 ----------

def _setup_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.6)
    section.right_margin = Cm(2.6)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = BODY_SIZE
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    fmt = normal.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    fmt.space_after = Pt(6)

    for name, size, bold in (
        ("Title", Pt(22), True),
        ("Heading 1", Pt(18), True),
        ("Heading 2", Pt(15), True),
        ("Heading 3", Pt(13), True),
        ("Heading 4", Pt(12), True),
    ):
        style = doc.styles[name]
        style.font.name = HEAD_FONT
        style.font.size = size
        style.font.bold = bold
        style.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
        style.paragraph_format.space_before = Pt(12 if name != "Title" else 0)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_page_number(footer)


# ---------- Markdown 解析 ----------

def _is_table_separator(line: str) -> bool:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c or "-") for c in cells)


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _disp_len(text: str) -> int:
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def _add_table(doc: Document, rows: list[list[str]]) -> None:
    width = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=width)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    weights = []
    for col in range(width):
        longest = max(_disp_len(row[col]) if col < len(row) else 0 for row in rows)
        weights.append(min(max(longest, 6), 26))
    total = float(sum(weights))
    widths = [max(0.15, weight / total) for weight in weights]
    scale = sum(widths)
    widths = [item / scale for item in widths]

    for index, fraction in enumerate(widths):
        table.columns[index].width = Cm(CONTENT_WIDTH_CM * fraction)

    for i, row in enumerate(rows):
        for j in range(width):
            cell = table.cell(i, j)
            cell.width = Cm(CONTENT_WIDTH_CM * widths[j])
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.line_spacing = 1.15
            text = row[j] if j < len(row) else ""
            _add_inline(paragraph, text, size=Pt(10))
            if i == 0:
                _shade(cell, "EDEDED")
                for run in paragraph.runs:
                    run.font.bold = True

    header_row = table.rows[0]._tr
    tr_pr = header_row.get_or_add_trPr()
    repeated = OxmlElement("w:tblHeader")
    repeated.set(qn("w:val"), "true")
    tr_pr.append(repeated)
    for row in table.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    doc.add_paragraph()


def _add_code_block(doc: Document, lines: list[str]) -> None:
    for line in lines or [""]:
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.space_after = Pt(0)
        fmt.space_before = Pt(0)
        fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE
        fmt.left_indent = Cm(0.4)
        _shade(paragraph, "F7F7F7")
        run = paragraph.add_run(line if line.strip() else " ")
        _set_font(run, CODE_FONT, CODE_SIZE)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def convert(md_text: str) -> Document:
    doc = Document()
    _setup_document(doc)

    lines = md_text.replace("\r\n", "\n").split("\n")
    i = 0
    first_heading = False
    para: list[str] = []
    quote: list[str] = []

    def flush_para() -> None:
        if para:
            paragraph = doc.add_paragraph()
            _add_inline(paragraph, _join_lines(para))
            para.clear()

    def flush_quote() -> None:
        if quote:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.6)
            _add_inline(paragraph, _join_lines(quote), color=RGBColor(0x44, 0x44, 0x44))
            for run in paragraph.runs:
                run.font.italic = True
            quote.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_para()
            flush_quote()
            i += 1
            continue

        if stripped.startswith("```"):
            flush_para()
            flush_quote()
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            _add_code_block(doc, code)
            continue

        if stripped == "<!-- pagebreak -->":
            flush_para()
            flush_quote()
            doc.add_page_break()
            i += 1
            continue

        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush_para()
            flush_quote()
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(6)
            _bottom_border(paragraph)
            i += 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            flush_para()
            flush_quote()
            level = len(heading.group(1))
            text = heading.group(2).strip()
            if level == 1 and not first_heading:
                paragraph = doc.add_paragraph(style="Title")
                _add_inline(paragraph, text, size=None)
                first_heading = True
            else:
                paragraph = doc.add_paragraph(style="Heading %d" % min(level, 4))
                _add_inline(paragraph, text, size=None)
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and _is_table_separator(lines[i + 1]):
            flush_para()
            flush_quote()
            rows = [_split_row(stripped)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            _add_table(doc, rows)
            continue

        if stripped.startswith(">"):
            flush_para()
            quote.append(stripped.lstrip(">").strip())
            i += 1
            continue

        image = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if image and Path(image.group(2)).exists():
            flush_para()
            flush_quote()
            doc.add_picture(image.group(2), width=Cm(15.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue

        bullet = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        if bullet:
            flush_para()
            flush_quote()
            indent = len(bullet.group(1)) // 2
            style = "List Bullet" if indent == 0 else "List Bullet %d" % min(indent + 1, 3)
            paragraph = doc.add_paragraph(style=style)
            _add_inline(paragraph, bullet.group(2))
            i += 1
            continue

        numbered = re.match(r"^(\s*)(\d+)[.)]\s+(.*)$", line)
        if numbered:
            flush_para()
            flush_quote()
            indent = len(numbered.group(1)) // 2
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.75 + indent * 0.6)
            paragraph.paragraph_format.first_line_indent = Cm(-0.75)
            paragraph.paragraph_format.space_after = Pt(3)
            _add_inline(paragraph, "%s. %s" % (numbered.group(2), numbered.group(3)))
            i += 1
            continue

        flush_quote()
        para.append(stripped)
        i += 1

    flush_para()
    flush_quote()
    return doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Markdown → docx")
    parser.add_argument("source")
    parser.add_argument("-o", "--out")
    args = parser.parse_args(argv)

    src = Path(args.source)
    out = Path(args.out) if args.out else src.with_suffix(".docx")
    doc = convert(src.read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
