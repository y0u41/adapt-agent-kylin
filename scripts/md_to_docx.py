#!/usr/bin/env python3
"""把 Markdown 转成可编辑的 Word 文档（.docx）。

只支持本项目文档用到的 Markdown 子集：
标题、段落、行内粗体/代码/链接、有序/无序列表、表格、围栏代码块、引用、分隔线、图片。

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


# ---------- 低层排版工具 ----------

def _set_font(run, name: str, size: Pt | None = None, bold: bool | None = None,
              color: RGBColor | None = None) -> None:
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


def _add_inline(paragraph, text: str) -> None:
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 4:
            run = paragraph.add_run(chunk[2:-2])
            _set_font(run, BODY_FONT, BODY_SIZE, bold=True)
        elif chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 2:
            run = paragraph.add_run(chunk[1:-1])
            _set_font(run, CODE_FONT, Pt(10.5))
            _shade_run(run, "F2F2F2")
        elif chunk.startswith("[") and "](" in chunk:
            match = re.match(r"\[([^\]]+)\]\(([^)]+)\)", chunk)
            if match:
                _add_hyperlink(paragraph, match.group(1), match.group(2))
            else:
                paragraph.add_run(chunk)
        else:
            run = paragraph.add_run(chunk)
            _set_font(run, BODY_FONT, BODY_SIZE)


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

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_page_number(footer)


# ---------- Markdown 解析 ----------

def _is_table_separator(line: str) -> bool:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c or "-") for c in cells)


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _add_table(doc: Document, rows: list[list[str]]) -> None:
    width = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=width)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(width):
            cell = table.cell(i, j)
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(2)
            text = row[j] if j < len(row) else ""
            _add_inline(paragraph, text)
            if i == 0:
                _shade(cell, "EDEDED")
                for run in paragraph.runs:
                    run.font.bold = True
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
    first_heading_done = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            _add_code_block(doc, code)
            continue

        if not stripped:
            i += 1
            continue

        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(6)
            _bottom_border(paragraph)
            i += 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            if level == 1 and not first_heading_done:
                paragraph = doc.add_paragraph(style="Title")
                _add_inline(paragraph, text)
                first_heading_done = True
            else:
                paragraph = doc.add_paragraph(style="Heading %d" % min(level, 4))
                _add_inline(paragraph, text)
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and _is_table_separator(lines[i + 1]):
            rows = [_split_row(stripped)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            _add_table(doc, rows)
            continue

        if stripped.startswith(">"):
            while i < len(lines) and lines[i].strip().startswith(">"):
                text = lines[i].strip().lstrip(">").strip()
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.left_indent = Cm(0.6)
                if text:
                    _add_inline(paragraph, text)
                    for run in paragraph.runs:
                        run.font.italic = True
                        run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
                i += 1
            continue

        image = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if image and Path(image.group(2)).exists():
            doc.add_picture(image.group(2), width=Cm(15.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue

        bullet = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        if bullet:
            indent = len(bullet.group(1)) // 2
            style = "List Bullet" if indent == 0 else "List Bullet %d" % min(indent + 1, 3)
            paragraph = doc.add_paragraph(style=style)
            _add_inline(paragraph, bullet.group(2))
            i += 1
            continue

        numbered = re.match(r"^(\s*)\d+[.)]\s+(.*)$", line)
        if numbered:
            paragraph = doc.add_paragraph(style="List Number")
            _add_inline(paragraph, numbered.group(2))
            i += 1
            continue

        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        _add_inline(paragraph, stripped)
        i += 1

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
