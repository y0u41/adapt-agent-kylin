#!/usr/bin/env python3
"""生成复赛答辩 PPT（9 页，约 10 分钟讲解）。

主线：结论先行 → 我做了什么 → 怎么做 → 结果 → 最终效果。
用法：
    python scripts/make_defense_ppt.py
    python scripts/make_defense_ppt.py --out docs/复赛/答辩.pptx --pdf
"""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.oxml.ns import qn
    from pptx.util import Inches, Pt
except ImportError:  # pragma: no cover
    raise SystemExit("需要 python-pptx：pip install -e '.[docs]'")

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_CANDIDATES = (
    ROOT / "assets" / "答辩PPT模板.pptx",
    ROOT / "参赛答辩PPT模板（供参考）.pptx",
    ROOT / "docs" / "复赛" / "参考" / "参赛答辩PPT模板（供参考）.pptx",
)
TEMPLATE = next((path for path in TEMPLATE_CANDIDATES if path.exists()), TEMPLATE_CANDIDATES[0])


def _default_output() -> str:
    """默认输出到根目录的 *-复赛材料/；没有该目录时回退 docs/复赛/。"""
    submit_dirs = sorted(ROOT.glob("*-复赛材料"))
    if submit_dirs:
        return str((submit_dirs[0] / "答辩.pptx").relative_to(ROOT))
    return "docs/复赛/答辩.pptx"

FONT = "微软雅黑"
ACCENT = RGBColor(0x48, 0x74, 0xCB)
ACCENT_DARK = RGBColor(0x2F, 0x4E, 0x8C)
ORANGE = RGBColor(0xEE, 0x82, 0x2F)
GREEN = RGBColor(0x75, 0xBD, 0x42)
DARK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x66, 0x66, 0x66)
LIGHT = RGBColor(0xEC, 0xF1, 0xFB)
PALE_ORANGE = RGBColor(0xFF, 0xF3, 0xE6)
BORDER = RGBColor(0xD5, 0xDF, 0xF2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CODE_BG = RGBColor(0xF3, 0xF5, 0xF9)


def _set_font(run, size: float, bold: bool = False, color: RGBColor = DARK) -> None:
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", FONT)


def _text(slide, x, y, w, h, lines, size=18, bold=False, color=DARK,
          align=PP_ALIGN.LEFT, spacing=1.2):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    for index, item in enumerate(lines if isinstance(lines, list) else [lines]):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = spacing
        paragraph.space_after = Pt(4)
        text, opts = (item, {}) if isinstance(item, str) else item
        run = paragraph.add_run()
        run.text = text
        _set_font(run, opts.get("size", size), opts.get("bold", bold), opts.get("color", color))
    return box


def _no_style(shape) -> None:
    element = shape._element
    style = element.find(qn("p:style"))
    if style is not None:
        element.remove(style)
    shape.shadow.inherit = False


def _card(slide, x, y, w, h, big, label, color=ACCENT, big_size=None, label_size=12):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = LIGHT
    shape.line.color.rgb = BORDER
    shape.line.width = Pt(1)
    shape.adjustments[0] = 0.08
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_top = Pt(4)
    frame.margin_bottom = Pt(4)
    frame.margin_left = Pt(4)
    frame.margin_right = Pt(4)
    p1 = frame.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = big
    size = big_size if big_size is not None else min(30, (w - 0.18) * 72 / max(len(big), 1) / 0.62)
    _set_font(r1, size, True, color)
    p2 = frame.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = Pt(2)
    r2 = p2.add_run()
    r2.text = label
    _set_font(r2, label_size, False, GREY)


def _panel(slide, x, y, w, h, title, bullets, color=ACCENT, body_size=13.5, title_size=18):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = color
    shape.line.width = Pt(1.5)
    shape.adjustments[0] = 0.04
    shape.text_frame.text = ""
    _text(slide, x + 0.25, y + 0.16, w - 0.5, 0.5,
          [(title, {"size": title_size, "bold": True, "color": color})])
    _text(slide, x + 0.25, y + 0.68, w - 0.5, h - 0.8, bullets, size=body_size, spacing=1.3)


def _stepbox(slide, x, y, w, h, title, desc, color=ACCENT):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = color
    shape.line.width = Pt(1.2)
    shape.adjustments[0] = 0.08
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_left = Pt(4)
    frame.margin_right = Pt(4)
    frame.margin_top = Pt(3)
    frame.margin_bottom = Pt(3)
    p1 = frame.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = title
    _set_font(r1, 14, True, color)
    p2 = frame.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = desc
    _set_font(r2, 10.5, False, GREY)


def _arrow(slide, x, y, text="→", color=ORANGE, size=16):
    _text(slide, x, y, 0.3, 0.35, [(text, {"size": size, "bold": True, "color": color})],
          align=PP_ALIGN.CENTER)


def _table(slide, rows, x, y, w, h, col_widths, font=12.5, header=True):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    total = sum(col_widths)
    for index, width in enumerate(col_widths):
        table.columns[index].width = Inches(w * width / total)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if header and r == 0:
                cell.fill.fore_color.rgb = ACCENT
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 == 1 else LIGHT
            frame = cell.text_frame
            frame.word_wrap = True
            paragraph = frame.paragraphs[0]
            run = paragraph.add_run()
            run.text = str(value)
            _set_font(run, font, bold=(header and r == 0),
                      color=WHITE if (header and r == 0) else DARK)
    return table


def _bar(slide, x, y, w, h, text, fill=LIGHT, color=ACCENT_DARK, size=15, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line if line is not None else fill
    shape.adjustments[0] = 0.15
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_left = Pt(12)
    frame.margin_right = Pt(12)
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    run = paragraph.add_run()
    run.text = text
    _set_font(run, size, True, color)
    return shape


def _title(slide, text, kicker=""):
    if kicker:
        _text(slide, 0.67, 0.30, 12.0, 0.32, [(kicker, {"size": 12, "bold": True, "color": ORANGE})])
    frame = slide.shapes.title.text_frame
    frame.text = ""
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = text
    _set_font(run, 27, True, ACCENT_DARK)


def _footer(slide, page):
    _text(slide, 0.67, 7.08, 9.5, 0.28,
          [("基于 AI 智能体的开源软件编译适配与自动化测试工具 · 2026-12", {"size": 9.5, "color": GREY})])
    _text(slide, 12.0, 7.08, 0.7, 0.28, [(str(page), {"size": 10.5, "color": GREY})], align=PP_ALIGN.RIGHT)


def _notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def _blank_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    for placeholder in list(slide.placeholders):
        if placeholder.placeholder_format.idx != 0:
            placeholder._element.getparent().remove(placeholder._element)
    return slide


def _set_cover(prs) -> None:
    slide = prs.slides[0]
    for shape in slide.shapes:
        if not shape.has_text_frame:
            continue
        name = shape.name
        if name == "文本框 1":
            frame = shape.text_frame
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "基于 AI 智能体的开源软件编译适配与自动化测试工具"
            _set_font(run, 29, True, ACCENT_DARK)
            shape.width = Inches(12.6)
            frame.word_wrap = True
        elif name == "文本框 56":
            frame = shape.text_frame
            for extra in frame.paragraphs[1:]:
                extra._element.getparent().remove(extra._element)
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "行则无隅"
            _set_font(run, 20, True, ORANGE)
        elif name == "文本框 2":
            frame = shape.text_frame
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "2026 年 12 月 ｜ 专题赛 · 任务一 ｜ KeePassXC 2.7.4"
            _set_font(run, 15, False, DARK)
        elif name == "文本框 41":
            frame = shape.text_frame
            first = frame.paragraphs[0]
            for extra in frame.paragraphs[1:]:
                extra._element.getparent().remove(extra._element)
            r1 = first.runs[0] if first.runs else first.add_run()
            for run in first.runs[1:]:
                run.text = ""
            r1.text = "答辩人：唐明宇"
            _set_font(r1, 15, False, DARK)
            second = frame.add_paragraph()
            second.space_before = Pt(36)
            r2 = second.add_run()
            r2.text = "队员：无"
            _set_font(r2, 15, False, DARK)
    _notes(
        slide,
        "各位评委好。我们参加的是专题赛任务一，目标是在银河麒麟 V10 SP1 上，"
        "用 AI 智能体把指定开源软件 KeePassXC 2.7.4 的源码自动变成可安装的 .deb，"
        "并输出软件画像与适配报告。下面按四件事汇报：我做了什么、怎么做的、结果如何、最终效果。",
    )


def build(prs) -> None:
    # 只保留模板封面
    sld_ids = prs.slides._sldIdLst
    for sld_id in list(sld_ids)[1:]:
        rel_id = sld_id.get(qn("r:id"))
        prs.part.drop_rel(rel_id)
        sld_ids.remove(sld_id)

    _set_cover(prs)

    # 1. 结论先行
    slide = _blank_slide(prs)
    _title(slide, "一条命令，把源码变成可安装的 .deb", "结论先行")
    _bar(slide, 0.67, 1.42, 11.9, 0.58,
         "源码输入 → 依赖修复 → 完整编译 → .deb / .desktop → 软件画像 → 适配报告",
         fill=PALE_ORANGE, color=ORANGE, size=13.5, line=ORANGE)
    cards = [
        ("5 / 5", "项目一次通过 · 4 种构建系统"),
        ("0", "人工干预"),
        ("4.78 MB", "KeePassXC .deb · Depends 19 项"),
        ("10/10 + 5/5", "软件画像：核心 + GUI"),
    ]
    for index, (big, label) in enumerate(cards):
        _card(slide, 0.67 + index * 3.02, 2.28, 2.82, 1.85, big, label)
    _text(slide, 0.67, 4.5, 11.9, 0.7, [
        ("目标不是“编过一次”，而是同一输入可重复得到一致的 .deb、软件画像和 8 章报告。",
         {"size": 18, "bold": True, "color": ACCENT_DARK}),
    ])
    _bar(slide, 0.67, 5.5, 11.9, 0.62,
         "2026-12-09 两次 clean：11 项对比 0 阻断、0 警告　｜　2026-12-22 独立复跑再次通过",
         fill=LIGHT, color=ACCENT_DARK, size=14)
    _footer(slide, 2)
    _notes(
        slide,
        "先给结论：一条命令，把源码变成可安装的 .deb。任务六个环节全部打通：源码输入、依赖自动修复、"
        "完整编译、.deb 和 .desktop 识别、软件画像、适配报告。结果四个数字：五个项目 5/5 通过，"
        "零人工干预，KeePassXC 产出 4.78 MB 的 .deb，Depends 19 项，软件画像核心 10 项、GUI 5 项全过。"
        "目标不是成功编译一次，而是同一输入可重复得到一致的结果：两次独立 clean 对比 11 项，"
        "0 阻断 0 警告；12 月 22 日又在 KeePassXC 上独立复跑通过。",
    )

    # 2. 我做了什么
    slide = _blank_slide(prs)
    _title(slide, "一套可运行的工具，不是一份方案", "我做了什么")
    steps = [
        ("01  run.sh", "一条命令入口"),
        ("02  bootstrap", "环境门禁 + 补包"),
        ("03  adapt", "编译 + 打包 .deb"),
        ("04  profile", "软件画像 JSON"),
        ("05  report", "8 章报告 + 证据"),
    ]
    for index, (title, desc) in enumerate(steps):
        x = 0.67 + index * 2.42
        _stepbox(slide, x, 1.5, 2.16, 1.25, title, desc)
        if index < 4:
            _arrow(slide, x + 2.17, 1.93)
    stats = [
        ("55 模块", "约 9,000 行代码 · 401 个函数"),
        ("4 种", "CMake / Autotools / Meson / Make"),
        ("299 项", "测试通过 · mypy 0 问题 · CI 绿"),
    ]
    for index, (big, label) in enumerate(stats):
        _card(slide, 0.67 + index * 4.05, 3.3, 3.8, 1.55, big, label, big_size=30)
    _text(slide, 0.67, 5.2, 11.9, 0.45, [
        ("仅依赖 Python 3 标准库 · 唯一编排循环 · 统一依赖知识库 · 内置 Skill 接口",
         {"size": 14, "color": GREY}),
    ])
    _bar(slide, 0.67, 5.9, 11.9, 0.62,
         "交付的是：可运行工具 + 一键入口 + 源码 + 测试 + 运行证据",
         fill=LIGHT, color=ACCENT_DARK, size=14)
    _footer(slide, 3)
    _notes(
        slide,
        "我具体做了什么？交付的是一套可运行的工具，不是一份方案。上面五个盒子就是完整工具链："
        "run.sh 一条命令入口，bootstrap 做环境门禁和补包，adapt 完成编译和打包，profile 输出软件画像，"
        "report 生成 8 章报告和证据。下面三个数字是工程的厚度：55 个模块约 9,000 行代码；"
        "支持 CMake、Autotools、Meson、Make 四种构建系统；299 项测试通过（另 1 项仅 Linux 跳过）、mypy 零问题、CI 绿。"
        "整个工具只依赖 Python 标准库，只有一个编排循环和一个依赖知识库，并带 Skill 接口。",
    )

    # 3. 怎么做①：依赖审计
    slide = _blank_slide(prs)
    _title(slide, "依赖不是试出来的，是审出来的", "怎么做 · 环境门禁")
    flow = [
        "① 扫源码 5 类来源",
        "② 生成 env-manifest",
        "③ 自动补装 5 个包",
        "④ 逐项校验 ready",
    ]
    for index, text in enumerate(flow):
        x = 0.67 + index * 3.05
        _stepbox(slide, x, 1.45, 2.74, 0.95, text, "")
        if index < 3:
            _arrow(slide, x + 2.75, 1.75)
    rows = [
        ["真实隐藏依赖", "来源", "为什么容易漏"],
        ["qtbase5-private-dev", "qpa/qplatformnativeinterface.h", "普通 Qt 开发包不含私有头"],
        ["libusb-1.0-0-dev", "内置 ykcore 的 find_library", "不在 find_package 列表"],
        ["libminizip-dev / libpcsclite-dev", "KeeShare / YubiKey 特性", "只在特定特性开启时暴露"],
    ]
    _table(slide, rows, 0.67, 2.85, 11.9, 2.35, [3.7, 4.4, 3.8], font=12.8)
    _bar(slide, 0.67, 5.55, 11.9, 0.62,
         "KeePassXC full 清单 25 个包 → 自动补装 5 个 → bootstrap ready=True、failures=[]",
         fill=LIGHT, color=ACCENT_DARK, size=14)
    _text(slide, 0.67, 6.35, 11.9, 0.35, [
        ("ready=false → adapt 直接拒绝启动；环境问题必须在编译前暴露。",
         {"size": 12.5, "color": GREY}),
    ])
    _footer(slide, 4)
    _notes(
        slide,
        "第一段怎么做：环境门禁。依赖不是等编译报错再试，而是直接静态扫描源码五类来源："
        "find_package、pkg_check_modules、find_library、外部 include 和 thirdparty。"
        "扫描后生成 env-manifest，再自动补齐缺失包，最后逐项校验包、头文件、命令和源码，ready 才允许编译。"
        "KeePassXC 的 full 清单有 25 个包，本次自动补装 5 个。表里是真实隐藏依赖：Qt 私有头对应 "
        "qtbase5-private-dev；内置 ykcore 的 find_library 对应 libusb-1.0-0-dev；KeeShare 和 YubiKey "
        "分别暴露 minizip 和 pcsc。环境不 ready，adapt 直接拒绝启动。",
    )

    # 4. 怎么做②：全链路
    slide = _blank_slide(prs)
    _title(slide, "编译、打包、画像、验证，一次自动完成", "怎么做 · 全链路")
    panels = [
        ("编译", [
            "• 373 个目标",
            "• 117.6 s · -j2",
            "• 一次通过",
            "• 4 种构建系统适配器",
        ]),
        ("打包", [
            "• 4.78 MB · 58 文件",
            "• dpkg-shlibdeps",
            "• Depends 19 项",
            "• 冲突自动 Replaces",
        ]),
        ("画像", [
            "• 核心 10/10",
            "• GUI 5/5",
            "• 59 界面文件",
            "• 12 窗口 · 81 动作",
        ]),
        ("验证", [
            "• dpkg -i 成功",
            "• KeePassXC 2.7.4",
            "• desktop 校验通过",
            "• ldd_missing=[]",
        ]),
    ]
    for index, (title, bullets) in enumerate(panels):
        x = 0.67 + index * 3.05
        _panel(slide, x, 1.45, 2.78, 3.15, title, bullets, color=ACCENT, body_size=12.3, title_size=17)
    _bar(slide, 0.67, 4.95, 11.9, 0.7,
         "交付：可安装 .deb + 软件画像 JSON + 8 章适配报告",
         fill=LIGHT, color=ACCENT_DARK, size=16)
    _text(slide, 0.67, 5.9, 11.9, 0.4, [
        ("落盘：state.json · verify.json · software-profile.json · report.md · decision-log.jsonl",
         {"size": 12.5, "color": GREY}),
    ])
    _bar(slide, 0.67, 6.35, 11.9, 0.42,
         "全程 0 人工干预：工具不读取 stdin，状态里 human_interventions=0。",
         fill=WHITE, color=GREY, size=11.8)
    _footer(slide, 5)
    _notes(
        slide,
        "第二段怎么做：全链路自动完成。编译阶段 373 个目标、117.6 秒、一次通过，底层有四种构建系统适配器；"
        "打包用 dpkg-shlibdeps 从二进制反推依赖，生成 4.78 MB、58 个文件的 .deb，Depends 19 项，"
        "文件冲突自动声明 Replaces；软件画像静态解析 .desktop、AppStream、.ui 和 ELF，核心 10 项加 GUI 5 项全过；"
        "验证阶段 dpkg -i 成功、版本号正常、desktop 校验通过、ldd 无缺失。每一步都落盘，"
        "所以交付的是可安装包、画像 JSON 和 8 章报告，全程零人工干预。",
    )

    # 5. 怎么做③：智能体
    slide = _blank_slide(prs)
    _title(slide, "模型只做判断，执行交给确定性代码", "怎么做 · 智能体")
    roles = [
        ("Planner", "模型", "评审构建计划"),
        ("Diagnoser", "模型", "错误分类与根因"),
        ("Fixer", "确定性代码", "校验后执行"),
    ]
    for index, (name, tag, desc) in enumerate(roles):
        x = 0.67 + index * 4.05
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.42), Inches(3.8), Inches(1.35))
        _no_style(shape)
        shape.fill.solid()
        shape.fill.fore_color.rgb = LIGHT
        shape.line.color.rgb = BORDER
        shape.adjustments[0] = 0.08
        frame = shape.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.margin_left = Pt(12)
        p = frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = name
        _set_font(r, 17, True, ACCENT_DARK)
        p2 = frame.add_paragraph()
        p2.alignment = PP_ALIGN.LEFT
        r2 = p2.add_run()
        r2.text = tag
        _set_font(r2, 11.5, True, ORANGE)
        r3 = p2.add_run()
        r3.text = "  ｜  " + desc
        _set_font(r3, 11.5, False, GREY)
    _panel(slide, 0.67, 3.05, 11.9, 1.75, "实测 · 受控场景 B（2026-12-08）", [
        "• 删除 libminizip-dev → Diagnoser：E1 · 0.92 · 2.04 s → 动作 install_package libminizip-dev",
        "• Fixer 通过 KB / apt 校验后执行 → 重新配置编译通过",
        "• 受控场景与回归：24 条决策，回填 100% · 证据完整 100% · 一次通过 100%（5 次调用，0 回退）",
    ], color=ORANGE, body_size=12.8, title_size=16)
    _panel(slide, 0.67, 4.98, 5.82, 1.45, "护栏", [
        "• 动作白名单 + 包名 KB / apt 校验，越界转 escalate.json",
    ], body_size=12.2, title_size=15)
    _panel(slide, 6.75, 4.98, 5.82, 1.45, "合规", [
        "• 默认 ADAPT_LLM=off；发布轮 0 次调用；审计 llm-calls.jsonl",
    ], color=GREEN, body_size=12.2, title_size=15)
    _text(slide, 0.67, 6.55, 11.9, 0.3, [
        ("外发只含 Tier-1 结构化字段与脱敏短片段，不传源码文件或完整日志。",
         {"size": 11.5, "color": GREY}),
    ])
    _footer(slide, 6)
    _notes(
        slide,
        "AI 智能体的位置很清楚：模型只做判断，执行交给确定性代码。Planner 用模型评审构建计划，"
        "Diagnoser 用模型做错误分类和根因判断，执行交给 Fixer：动作必须在白名单，包名必须通过知识库和 apt 校验。"
        "这是 12 月 8 日场景 B 的实测：删掉 libminizip-dev，模型判 E1、置信度 0.92、2 秒返回，给出安装动作，"
        "Fixer 校验后执行，重新编译通过。受控场景与回归共 24 条决策，回填、证据完整、一次通过都是 100%，"
        "5 次真实调用零回退。默认模型关闭，发布轮零调用；外发只有结构化字段和脱敏短片段；越界就产出 "
        "escalate.json，带证据交接，不猜。",
    )

    # 6. 结果：五项目矩阵
    slide = _blank_slide(prs)
    _title(slide, "五个项目 5/5 成功，覆盖四种构建系统", "结果")
    _text(slide, 0.67, 1.38, 11.9, 0.4, [
        ("目标软件 KeePassXC 2.7.4：373 目标 · 117.6 s · 4.78 MB · Depends 19 项 · 画像 10/10 + 5/5",
         {"size": 13.5, "bold": True, "color": ACCENT_DARK}),
    ])
    rows = [
        ["项目", "构建系统", "类型", "状态", ".deb", "软件画像"],
        ["KeePassXC 2.7.4", "CMake", "GUI", "✅ ok", "4.78 MB", "核心 10/10 + GUI 5/5"],
        ["jq 1.7.1", "Autotools", "CLI", "✅ ok", "1.9 MB", "核心 8/9"],
        ["libmpdclient 2.20", "Meson", "库", "✅ ok", "120 KB", "核心 8/9"],
        ["lz4 1.9.4", "Make", "CLI + 库", "✅ ok", "167 KB", "核心 8/9"],
        ["zlib 1.3.1", "CMake", "库", "✅ ok", "98 KB", "核心 8/9"],
    ]
    _table(slide, rows, 0.67, 1.9, 11.9, 3.05, [2.7, 1.7, 1.3, 1.2, 1.5, 3.5], font=12.3)
    cards = [
        ("0", "人工干预"),
        ("5 / 5", "全部安装成功"),
        ("133 条", "依赖映射 · apt 验证"),
    ]
    for index, (big, label) in enumerate(cards):
        _card(slide, 0.67 + index * 4.05, 5.15, 3.8, 1.0, big, label, big_size=23, label_size=11)
    _bar(slide, 0.67, 6.35, 11.9, 0.52,
         "CLI/库唯一缺项是 vendor（不猜）；zlib 自动 Replaces；不支持输入产出 escalate.json，不假装成功。",
         fill=PALE_ORANGE, color=ORANGE, size=11.8, line=ORANGE)
    _footer(slide, 7)
    _notes(
        slide,
        "结果如何？目标软件 KeePassXC：373 个构建目标，117.6 秒，4.78 MB 的 .deb，Depends 19 项，"
        "画像核心 10 项、GUI 5 项全过。这套工具也不是只能跑 KeePassXC：12 月 14 日发布轮五个项目 5/5，"
        "覆盖 CMake、Autotools、Meson、Make，包含 GUI、CLI 和库。"
        "五个项目全部安装成功，零人工干预；zlib 自动声明 Replaces 解决文件冲突；CLI 和库项目唯一缺项是 vendor，"
        "因为没有 AppStream 元数据我们不猜。不在支持矩阵内的输入不假装成功，会产出 escalate.json。",
    )

    # 7. 工程质量
    slide = _blank_slide(prs)
    _title(slide, "可复现、可审计、可维护", "结果 · 工程质量")
    _panel(slide, 0.67, 1.42, 3.78, 3.95, "可复现", [
        "• 两次独立 clean：11 项 0 阻断 0 警告",
        "• 输入指纹一致；续跑跳过 7 个阶段",
        "• 文件清单 / 大小 / 画像一致",
        "• 不承诺字节级：包内含构建时间",
    ], body_size=12.2)
    _panel(slide, 4.73, 1.42, 3.78, 3.95, "可审计", [
        "• 五元组：动作、证据、理由、预期、结果",
        "• 报告数字可回溯到 JSON 与日志",
        "• 失败：escalate.json 带证据交接",
        "• 证据按轮次归档，可逐项复核",
    ], color=ORANGE, body_size=12.2)
    _panel(slide, 8.79, 1.42, 3.78, 3.95, "可维护", [
        "• 299 项测试通过；mypy 0；CI 绿",
        "• 1 条编排路径、1 份依赖知识库",
        "• 结构门禁：重复符号 0、私有访问 0",
        "• 外部命令只在 runner.py",
    ], color=GREEN, body_size=12.2)
    _bar(slide, 0.67, 5.65, 11.9, 0.65,
         "可复现口径：控制字段、文件清单、大小与画像一致；所有结论可指到文件。",
         fill=LIGHT, color=ACCENT_DARK, size=14)
    _text(slide, 0.67, 6.45, 11.9, 0.3, [
        ("证据：docs/runs/2026-12-09-clean-ab/ · 2026-12-14-release/ · verify-evidence.tar.gz（12-22）",
         {"size": 10.5, "color": GREY}),
    ])
    _footer(slide, 8)
    _notes(
        slide,
        "工程质量用三个词总结：可复现、可审计、可维护。可复现：12 月 9 日两次独立从干净快照还原，"
        "11 项对比零阻断零警告，输入指纹一致，续跑能安全跳过七个阶段；我们如实说明不承诺 .deb 字节级一致，"
        "承诺的是控制字段、文件清单、大小和画像一致。可审计：每个动作都有决策五元组，报告数字能回溯到 "
        "JSON 和日志，失败有 escalate.json。可维护：299 项测试通过（另 1 项仅 Linux 跳过）、mypy 零问题、CI 绿，一条编排路径、"
        "一份依赖知识库，外部命令只在一个入口，结构门禁锁死重复符号和私有访问。",
    )

    # 8. 最终效果与结尾
    slide = _blank_slide(prs)
    _title(slide, "最终效果：一条命令，交付一组可核验产物", "最终效果")
    code = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.67), Inches(1.45), Inches(11.9), Inches(0.78))
    _no_style(code)
    code.fill.solid()
    code.fill.fore_color.rgb = CODE_BG
    code.line.color.rgb = RGBColor(0xD9, 0xDC, 0xE2)
    frame = code.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_left = Pt(12)
    run = frame.paragraphs[0].add_run()
    run.text = "bash run.sh all --src keepassxc-2.7.4 --yes --feature-mode full --jobs 2 --install-deb"
    _set_font(run, 13, False, RGBColor(0x33, 0x33, 0x33))
    cards = [
        ("4.78 MB", "可安装 .deb · Depends 19 项"),
        ("10/10 + 5/5", "软件画像：核心 + GUI"),
        ("8 章", "适配报告 + 证据链"),
        ("0 人工", "全链路 155.8 s · 构建 117.6 s"),
    ]
    for index, (big, label) in enumerate(cards):
        _card(slide, 0.67 + index * 3.02, 2.55, 2.82, 1.65, big, label)
    _bar(slide, 0.67, 4.55, 11.9, 0.85,
         "不是成功编译了一次，而是每次都把源码变成可复现、可审计、可交付的 .deb。",
         fill=ACCENT, color=WHITE, size=18)
    _text(slide, 0.67, 5.65, 11.9, 0.4, [
        ("如实说明：10-clean 非裸系统 · 画像静态解析 · OOM 降并发未真机触发 · 发布轮 0 次 LLM 调用（智能体证据在受控场景）",
         {"size": 11.5, "color": GREY}),
    ], align=PP_ALIGN.CENTER)
    _text(slide, 0.67, 6.25, 11.9, 0.4, [
        ("谢谢，欢迎提问", {"size": 16, "color": ACCENT_DARK, "bold": True}),
    ], align=PP_ALIGN.CENTER)
    _footer(slide, 9)
    _notes(
        slide,
        "最终效果：用户只需要执行这一条命令，工具就自动完成环境检查、依赖补齐、构建、打包、画像、"
        "安装验证和报告，全程零人工干预。KeePassXC 全链路 155.8 秒，其中构建 117.6 秒；拿到的不是一堆日志，"
        "而是四类可核验产物：4.78 MB 可安装 .deb、核心 10 项加 GUI 5 项的软件画像、8 章适配报告、"
        "以及零人工干预的全链路证据。最后如实说明边界：10-clean 不是裸系统，画像为静态解析，"
        "OOM 降并发没有在真机触发，发布轮没有调用模型，智能体证据在受控场景。"
        "一句话收尾：我们不是成功编译了一次，而是每次都把源码变成可复现、可审计、可交付的 .deb。谢谢，欢迎提问。",
    )


def export_pdf(pptx_path: Path) -> Path:
    import subprocess

    script = (
        "$ErrorActionPreference='Stop';"
        "$app=New-Object -ComObject PowerPoint.Application;"
        "$doc=$app.Presentations.Open('%s',$true,$false,$false);"
        "$doc.SaveAs('%s',32);"
        "$doc.Close();"
        "$app.Quit()" % (pptx_path.resolve(), pptx_path.with_suffix(".pdf").resolve())
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    return pptx_path.with_suffix(".pdf")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成答辩 PPT")
    parser.add_argument("--template", default=str(TEMPLATE))
    parser.add_argument("--out", default=_default_output())
    parser.add_argument("--pdf", action="store_true")
    args = parser.parse_args(argv)

    prs = Presentation(args.template)
    build(prs)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    print(out)
    if args.pdf:
        print(export_pdf(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
