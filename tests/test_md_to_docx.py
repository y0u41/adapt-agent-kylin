from __future__ import annotations

import pytest

docx = pytest.importorskip("docx")
from docx import Document  # noqa: E402

from scripts.md_to_docx import convert  # noqa: E402

SAMPLE = """# 标题

普通段落，含 **粗体**、`code` 与 [链接](https://example.com)。

## 二级

- 第一项
- 第二项

| 列 A | 列 B |
|---|---|
| 1 | 2 |

```text
echo hi
```

> 引用一行
"""


def test_convert_builds_heading_table_and_code(tmp_path):
    path = tmp_path / "sample.docx"
    convert(SAMPLE).save(str(path))
    doc = Document(str(path))
    texts = [p.text for p in doc.paragraphs]
    assert "标题" in texts
    assert "echo hi" in texts
    assert len(doc.tables) == 1
    assert doc.tables[0].cell(0, 0).text == "列 A"
    assert doc.tables[0].cell(1, 1).text == "2"


def test_convert_leaves_no_markdown_markers(tmp_path):
    path = tmp_path / "sample.docx"
    convert(SAMPLE).save(str(path))
    doc = Document(str(path))
    for paragraph in doc.paragraphs:
        assert "**" not in paragraph.text
        assert "```" not in paragraph.text
        assert not paragraph.text.startswith("|")


def test_convert_bold_and_code_runs(tmp_path):
    path = tmp_path / "sample.docx"
    convert(SAMPLE).save(str(path))
    doc = Document(str(path))
    paragraph = next(p for p in doc.paragraphs if "普通段落" in p.text)
    runs = {r.text: r for r in paragraph.runs}
    assert runs["粗体"].font.bold is True
    assert runs["code"].font.name == "Consolas"


def test_soft_wrap_lines_join_into_one_paragraph(tmp_path):
    text = "这是一段没有空行的长文字，\n继续写在第二行。\n\n下一段。\n"
    doc = convert(text)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    assert paragraphs[0] == "这是一段没有空行的长文字，继续写在第二行。"
    assert paragraphs[1] == "下一段。"


def test_numbered_list_keeps_own_numbers(tmp_path):
    text = "1. 第一\n2. 第二\n\n正文\n\n1. 另一个列表\n2. 还是从一开始\n"
    doc = convert(text)
    texts = [p.text for p in doc.paragraphs if p.text.strip()]
    assert "1. 第一" in texts
    assert "2. 第二" in texts
    assert "1. 另一个列表" in texts
