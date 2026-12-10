# -*- coding: utf-8 -*-
"""把技术方案 docx 反向导出为 Markdown，保持与 docx 内容一致。

只读取 docx，不修改它。用途：docx 成为主文件后，让 Markdown 底稿同步。

用法：
    python scripts/docx_to_md.py docs/初赛/技术方案/技术方案.docx docs/初赛/技术方案/技术方案.md
"""

import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table

IMG_MAP = {
    "图 2-1": "assets/fig-2-1-architecture.png",
    "图 2-2": "assets/fig-2-2-state-machine.png",
    "图 5-1": "assets/fig-5-1-first-failure.png",
    "图 5-2": "assets/fig-5-2-configure-ok.png",
}


def has_drawing(p):
    return bool(p._p.findall(".//" + qn("w:drawing")))


def is_code(p):
    ppr = p._p.find(qn("w:pPr"))
    if ppr is None:
        return False
    shd = ppr.find(qn("w:shd"))
    return shd is not None and shd.get(qn("w:fill")) in ("F5F5F5", "F2F2F2")


def inline_text(p):
    """按 run 还原 **加粗** 与 `行内代码` 标记。"""
    segs = []  # (text, bold, code)

    for r in p.runs:
        if r._element.findall(".//" + qn("w:drawing")):
            continue
        t = r.text
        if not t:
            continue
        bold = bool(r.font.bold)
        code = (r.font.name or "").lower().startswith("consolas")
        if segs and segs[-1][1] == bold and segs[-1][2] == code:
            segs[-1] = (segs[-1][0] + t, bold, code)
        else:
            segs.append((t, bold, code))

    out = []
    for text, bold, code in segs:
        s = f"`{text}`" if code else text
        if bold:
            s = f"**{s}**"
        out.append(s)
    return "".join(out)


def cover_value(p):
    return p.text.replace("\t", " ").strip().rstrip("： ").strip()


def image_width_cm(p):
    ext = p._p.find(".//" + qn("wp:extent"))
    if ext is None:
        return 15.0
    return int(ext.get("cx")) / 360000.0


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    doc = Document(str(src))

    # ---------- 封面 ----------
    cover = []
    for p in doc.paragraphs:
        if p.text.strip().startswith("目") and p.text.strip().endswith("录"):
            break
        cover.append(p)

    nonempty = [p for p in cover if p.text.strip()]
    meta = {}
    if nonempty:
        meta["contest"] = nonempty[0].text.strip()
    for idx, p in enumerate(nonempty):
        if p.text.strip().startswith("技术方案") and idx > 0:
            meta["subtitle"] = p.text.strip()
            meta["title"] = nonempty[idx - 1].text.strip().replace("\n", "|")
            break

    import re
    for p in nonempty:
        t = p.text.replace("\t", " ").strip()
        if re.match(r"^\d{4}\s*年", t):
            meta["date"] = t
        for key, field in (("目标软件：", "software"),
                           ("验证方向：", "direction"),
                           ("参赛团队：", "team"),
                           ("团队成员：", "members"),
                           ("所在单位：", "org")):
            if t.startswith(key):
                meta[field] = t[len(key):].strip()

    header = ""
    if doc.sections and doc.sections[0].header.paragraphs:
        header = doc.sections[0].header.paragraphs[0].text.strip()
    meta["header"] = header

    order = ["title", "subtitle", "contest", "software", "direction",
             "team", "members", "org", "date", "header"]
    lines = ["---"]
    for k in order:
        if meta.get(k):
            lines.append(f"{k}: {meta[k]}")
    lines.append("---")
    lines.append("")

    # ---------- 正文 ----------
    blocks = []
    for child in doc.element.body:
        if child.tag == qn("w:p"):
            blocks.append(Paragraph(child, doc))
        elif child.tag == qn("w:tbl"):
            blocks.append(Table(child, doc))

    started = False
    prev_image_w = None
    i = 0
    while i < len(blocks):
        b = blocks[i]

        if isinstance(b, Table):
            rows = []
            for row in b.rows:
                cells = [" ".join(c.text.split()) for c in row.cells]
                rows.append(cells)
            if rows:
                lines.append("| " + " | ".join(rows[0]) + " |")
                lines.append("|" + "|".join(["---"] * len(rows[0])) + "|")
                for r in rows[1:]:
                    lines.append("| " + " | ".join(r) + " |")
                lines.append("")
            i += 1
            continue

        p = b
        style = p.style.name
        text = p.text.strip()

        if style.startswith("toc"):
            i += 1
            continue

        if style == "Heading 1" and text.replace("　", "") == "摘要":
            started = True
        if not started:
            i += 1
            continue

        if has_drawing(p):
            prev_image_w = round(image_width_cm(p))
            i += 1
            continue

        if is_code(p):
            buf = []
            while i < len(blocks) and not isinstance(blocks[i], Table) \
                    and is_code(blocks[i]):
                buf.append(blocks[i].text.rstrip())
                i += 1
            lines.append("```json")
            lines.extend(buf)
            lines.append("```")
            lines.append("")
            continue

        if not text:
            i += 1
            continue

        if style == "Heading 1":
            lines.append(f"# {text}")
            lines.append("")
        elif style == "Heading 2":
            lines.append(f"## {text}")
            lines.append("")
        elif text.startswith("图 ") and prev_image_w is not None:
            key = " ".join(text.split()[:2])
            path = IMG_MAP.get(key, "assets/unknown.png")
            suffix = "" if prev_image_w >= 15 else f"{{w={prev_image_w}}}"
            lines.append(f"![{text}]({path}){suffix}")
            lines.append("")
            prev_image_w = None
        elif text.startswith("表 "):
            lines.append(text)
            lines.append("")
        elif text.startswith("["):
            lines.append(inline_text(p))
            lines.append("")
        elif text.startswith("关键词"):
            lines.append(inline_text(p))
            lines.append("")
        else:
            lines.append(inline_text(p))
            lines.append("")
        i += 1

    dst.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print("OK", dst)


if __name__ == "__main__":
    main()
