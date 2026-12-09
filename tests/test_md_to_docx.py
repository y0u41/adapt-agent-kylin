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
