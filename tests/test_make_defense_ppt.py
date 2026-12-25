from __future__ import annotations

import pytest

pptx = pytest.importorskip("pptx")
from pptx import Presentation  # noqa: E402

from scripts import make_defense_ppt as m  # noqa: E402

pytestmark = pytest.mark.skipif(not m.TEMPLATE.exists(), reason="官方模板不在仓库")


def test_build_creates_nine_slides(tmp_path):
    prs = Presentation(str(m.TEMPLATE))
    m.build(prs)
    assert len(prs.slides) == 9
    out = tmp_path / "deck.pptx"
    prs.save(str(out))
    assert out.stat().st_size > 0


def test_slide_titles_and_notes():
    prs = Presentation(str(m.TEMPLATE))
    m.build(prs)
    titles = [slide.shapes.title.text for slide in prs.slides if slide.shapes.title is not None]
    assert "一条命令，把源码变成可安装的 .deb" in titles
    assert "一套可运行的工具，不是一份方案" in titles
    assert "依赖不是试出来的，是审出来的" in titles
    assert "五个项目 5/5 成功，覆盖四种构建系统" in titles
    assert "最终效果：一条命令，交付一组可核验产物" in titles
    for slide in prs.slides:
        assert slide.notes_slide.notes_text_frame.text.strip()


def test_cover_is_customised():
    prs = Presentation(str(m.TEMPLATE))
    m.build(prs)
    texts = [shape.text_frame.text for shape in prs.slides[0].shapes if shape.has_text_frame]
    joined = "\n".join(texts)
    assert "开源软件编译适配与自动化测试工具" in joined
    assert "专题赛 · 任务一" in joined
    assert "行则无隅" in joined
