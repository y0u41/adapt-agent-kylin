#!/usr/bin/env python3
"""生成答辩 PPT（基于官方模板，10 页）。

用法：
    python scripts/make_defense_ppt.py
    python scripts/make_defense_ppt.py --out docs/复赛/答辩.pptx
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
except ImportError:  # pragma: no cover - 缺少文档依赖时给出可执行提示
    raise SystemExit("需要 python-pptx：pip install -e '.[docs]'")

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_CANDIDATES = (
    ROOT / "参赛答辩PPT模板（供参考）.pptx",
    ROOT / "docs" / "复赛" / "参考" / "参赛答辩PPT模板（供参考）.pptx",
)
TEMPLATE = next((path for path in TEMPLATE_CANDIDATES if path.exists()), TEMPLATE_CANDIDATES[0])

FONT = "微软雅黑"
ACCENT = RGBColor(0x48, 0x74, 0xCB)
ACCENT_DARK = RGBColor(0x2F, 0x4E, 0x8C)
ORANGE = RGBColor(0xEE, 0x82, 0x2F)
DARK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x66, 0x66, 0x66)
LIGHT = RGBColor(0xEC, 0xF1, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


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
    """去掉主题形状样式（否则会带倒影/阴影）。"""
    element = shape._element
    style = element.find(qn("p:style"))
    if style is not None:
        element.remove(style)
    shape.shadow.inherit = False


def _card(slide, x, y, w, h, big, label, color=ACCENT):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = LIGHT
    shape.line.color.rgb = RGBColor(0xD5, 0xDF, 0xF2)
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
    size = min(30, (w - 0.18) * 72 / max(len(big), 1) / 0.62)
    _set_font(r1, size, True, color)
    p2 = frame.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = Pt(2)
    r2 = p2.add_run()
    r2.text = label
    _set_font(r2, 13, False, GREY)


def _panel(slide, x, y, w, h, title, bullets, color=ACCENT):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(shape)
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = color
    shape.line.width = Pt(1.5)
    shape.adjustments[0] = 0.04
    shape.text_frame.text = ""
    _text(slide, x + 0.25, y + 0.18, w - 0.5, 0.5, [(title, {"size": 18, "bold": True, "color": color})])
    _text(slide, x + 0.25, y + 0.72, w - 0.5, h - 0.85, bullets, size=13.5, spacing=1.3)


def _table(slide, rows, x, y, w, h, col_widths, font=13, header=True):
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
            _set_font(run, font, bold=(header and r == 0), color=WHITE if (header and r == 0) else DARK)
    return table


def _title(slide, text, kicker=""):
    if kicker:
        _text(slide, 0.67, 0.34, 12.0, 0.35, [(kicker, {"size": 12, "bold": True, "color": ORANGE})])
    frame = slide.shapes.title.text_frame
    frame.text = ""
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = text
    _set_font(run, 27, True, ACCENT_DARK)


def _footer(slide, page):
    _text(slide, 0.67, 7.05, 8.0, 0.3, [("KeePassXC 2.7.4 · 麒麟 V10 SP1 · 2026-12", {"size": 10, "color": GREY})])
    _text(slide, 12.0, 7.05, 0.7, 0.3, [(str(page), {"size": 11, "color": GREY})], align=PP_ALIGN.RIGHT)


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
        if name == "文本框 1":  # 主标题
            frame = shape.text_frame
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "开源软件编译适配与自动化测试工具"
            _set_font(run, 40, True, ACCENT_DARK)
            shape.width = Inches(12.4)
            frame.word_wrap = False
        elif name == "文本框 56":  # 赛项
            frame = shape.text_frame
            for extra in frame.paragraphs[1:]:
                extra._element.getparent().remove(extra._element)
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "专题赛 · 任务一"
            _set_font(run, 20, True, ORANGE)
        elif name == "文本框 2":  # 日期
            frame = shape.text_frame
            paragraph = frame.paragraphs[0]
            for run in paragraph.runs[1:]:
                run.text = ""
            run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
            run.text = "2026 年 12 月"
            _set_font(run, 18, False, DARK)
    _notes(
        slide,
        "各位评委上午好。我们做的是专题赛任务一：在麒麟 V10 SP1 上，用 AI 智能体完成"
        "开源软件的编译适配与自动化测试。目标软件是 KeePassXC 2.7.4。"
        "接下来用 8 分钟讲清楚三件事：为什么要重做环境阶段、工具怎么工作、结果能不能被复核。",
    )


def build(prs) -> None:
    # 删除模板自带的示例页，只保留封面
    sld_ids = prs.slides._sldIdLst
    for sld_id in list(sld_ids)[1:]:
        rel_id = sld_id.get(qn("r:id"))
        prs.part.drop_rel(rel_id)
        sld_ids.remove(sld_id)

    _set_cover(prs)

    # 1. 结论
    slide = _blank_slide(prs)
    _title(slide, "一条命令，把源码变成可安装的 .deb", "结论")
    cards = [
        ("373", "构建目标"),
        ("117.6 s", "构建耗时"),
        ("4.78 MB", "可安装 .deb"),
        ("10/10+5/5", "软件画像"),
    ]
    for index, (big, label) in enumerate(cards):
        _card(slide, 0.75 + index * 3.05, 2.05, 2.75, 1.75, big, label)
    _text(
        slide, 0.75, 4.25, 11.9, 0.6,
        [("发布轮 Depends 19 项。12-09 两次 clean：11 项检查，0 阻断，0 警告", {"size": 18, "bold": True, "color": ORANGE})],
    )
    _text(
        slide, 0.75, 5.0, 11.9, 1.6,
        [
            "全程 --yes 无人值守：依赖安装、编译、打包、画像、安装验证、报告生成。",
            "通用化：同一套工具已跑通 5 个项目（CMake / Autotools / Meson / Make），含 GUI、CLI 与库。",
            "证据：docs/runs/2026-12-14-release/、docs/runs/2026-12-09-clean-ab/",
        ],
        size=13, color=GREY,
    )
    _footer(slide, 2)
    _notes(
        slide,
        "先看结论。一条命令，373 个构建目标，117.6 秒编完，产出 4,782,948 字节的 deb，"
        "画像核心 10 项、界面 5 项全过，Depends 19 项。"
        "可复现看 12 月 9 日两次独立 clean：11 项检查没有阻断、没有警告。那一轮画像记的是 15/15，是旧计分。"
        "同一套工具还跑通了 jq、libmpdclient、lz4、zlib，覆盖 Autotools、Meson、Make 与库项目。"
        "后面每一页的数字，都能在证据目录里找到文件。",
    )

    # 2. 痛点
    slide = _blank_slide(prs)
    _title(slide, "真正卡住我们的，不是编译", "问题")
    rows = [
        ["卡点", "根因", "归类"],
        ["sudo: 需要密码", "VM 未配置免密", "环境"],
        ["qpa/…nativeinterface.h", "私有头在 qtbase5-private-dev", "隐藏依赖"],
        ["libusb-1.0 找不到", "ykcore 用 find_library", "隐藏依赖"],
        ["tar: 目录不存在", "新快照没有任务目录", "环境漂移"],
        ["logs/logs/…", "旧工具包", "版本漂移"],
        ["画像 13/15", "上游 appdata XML 畸形", "数据边界"],
    ]
    _table(slide, rows, 0.67, 1.55, 11.9, 3.75, [3.0, 5.4, 2.2], font=13)
    bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.67), Inches(5.55), Inches(11.9), Inches(1.05))
    _no_style(bar)
    bar.fill.solid()
    bar.fill.fore_color.rgb = RGBColor(0xFF, 0xF3, 0xE6)
    bar.line.color.rgb = ORANGE
    bar.adjustments[0] = 0.15
    bar.text_frame.word_wrap = True
    paragraph = bar.text_frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    run = paragraph.add_run()
    run.text = "9 类卡点，0 类来自编译能力本身 —— 环境准备必须独立成阶段"
    _set_font(run, 18, True, ORANGE)
    _footer(slide, 3)
    _notes(
        slide,
        "这是我们在 12 月 8 日之前的复盘。九类卡点，没有一类是编译器不行：sudo 没配免密、"
        "私有头文件不在普通 Qt 包里、旧工具包导致参数不认识、快照里没有目录。"
        "共同点是环境没有被当成一个可验收的阶段。所以我们把工具改成两段：先准备环境，"
        "不通过就不许编译。",
    )

    # 3. 方案
    slide = _blank_slide(prs)
    _title(slide, "环境与构建分离：门禁不通过就不启动", "方案")
    _panel(
        slide, 0.67, 1.45, 5.6, 3.4, "bootstrap · 环境准备",
        [
            "• 系统 / 内存 / 磁盘 / swap 检查",
            "• 源码依赖审计：CMake 模块、pkg-config、库",
            "• 以及头文件与 thirdparty",
            "• 生成 env-manifest.json（minimal / full 两套）",
            "• 安装缺失 apt 包",
            "• 逐项校验包、头文件、命令、源码",
            "• 输出 bootstrap.json 门禁结论",
        ],
    )
    _panel(
        slide, 7.07, 1.45, 5.6, 3.4, "adapt · 全链路",
        [
            "• preflight：校验 manifest 哈希与工具版本",
            "• analyze / plan：源码感知 + 构建计划",
            "• install / configure / build",
            "• install-stage / package：暂存树 → .deb",
            "• artifacts / software-profile",
            "• verify / report：安装冒烟 + 8 章报告",
            "• 失败：首错 ±10 行 → 诊断 → 修复（≤3 次）",
        ],
        color=ORANGE,
    )
    _text(
        slide, 0.67, 5.25, 11.9, 0.6,
        [("bootstrap.ready = false  →  adapt 直接拒绝启动（本次两轮均为 true）",
          {"size": 16, "bold": True, "color": ACCENT_DARK})],
    )
    _text(
        slide, 0.67, 5.85, 11.9, 0.9,
        [("本次两轮各补装 5 个包：libminizip-dev、libpcsclite-dev、libreadline-dev、"
          "libusb-1.0-0-dev、qtbase5-private-dev。",
          {"size": 12.5, "color": GREY})],
    )
    _footer(slide, 4)
    _notes(
        slide,
        "左边是环境阶段，右边是构建阶段。环境阶段从源码静态审计依赖，生成清单，装包，再逐项校验。"
        "它的结论写在 bootstrap.json 里，ready 为 false 时，adapt 直接拒绝启动。"
        "这解决了三类问题：环境漏配、隐藏依赖、版本漂移。",
    )

    # 4. 依赖
    slide = _blank_slide(prs)
    _title(slide, "依赖不是试出来的，是审出来的", "依赖分析")
    for index, (big, label) in enumerate([("12", "声明的依赖"), ("25", "apt 包（full）"), ("17", "头文件检查")]):
        _card(slide, 0.67 + index * 2.15, 1.45, 1.95, 1.2, big, label)
    rows = [
        ["隐藏依赖", "来源", "为什么容易漏"],
        ["qtbase5-private-dev", "qpa/qplatformnativeinterface.h", "普通 Qt 开发包不含私有头"],
        ["libusb-1.0-0-dev", "内置 ykcore 的 find_library", "不在 find_package 列表"],
        ["libminizip-dev", "KeeShare 特性", "受 WITH_XC_KEESHARE 保护"],
        ["libpcsclite-dev", "PCSC / YubiKey", "受 WITH_XC_YUBIKEY 保护"],
        ["libreadline-dev", "FindReadline.cmake", "可选组件，报错不直观"],
        ["libqt5x11extras5-dev", "自动输入特性", "与 autotype 绑定"],
    ]
    _table(slide, rows, 0.67, 2.95, 11.9, 3.25, [3.3, 4.6, 4.0], font=12.5)
    _text(slide, 0.67, 6.35, 11.9, 0.5, [("minimal 16 个包 / full 25 个包，full 多出的 9 个全部有出处",
                                          {"size": 13, "color": GREY})])
    _footer(slide, 5)
    _notes(
        slide,
        "我们的依赖清单不是等编译报错。工具扫 find_package、pkg_check_modules、find_library、"
        "外部头文件和内置 thirdparty。表里六个是典型隐藏依赖：比如 Qt 私有头，普通 qtbase5-dev "
        "里没有，只有 qtbase5-private-dev 才有；再比如 libusb，不在 CMake 的 find_package 里，"
        "是内置 ykcore 用 find_library 找的。这些靠试错，一轮十几分钟。",
    )

    # 5. 智能体
    slide = _blank_slide(prs)
    _title(slide, "模型只做判断，执行交给确定性代码", "智能体")
    boxes = [
        (0.67, "Planner", "评审构建计划", "参数必须来自源码开关，非法输出回退规则计划"),
        (4.72, "Diagnoser", "判错因、给一个动作", "只收首错前后 10 行，不收回溯全量日志"),
        (8.77, "Fixer", "校验并执行", "动作白名单 + 包名过 KB / apt 校验，对不上就升级"),
    ]
    for x, name, role, desc in boxes:
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.45), Inches(3.85), Inches(1.75))
        _no_style(shape)
        shape.fill.solid()
        shape.fill.fore_color.rgb = LIGHT
        shape.line.color.rgb = RGBColor(0xD5, 0xDF, 0xF2)
        shape.adjustments[0] = 0.08
        frame = shape.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = MSO_ANCHOR.TOP
        frame.margin_left = Pt(14)
        frame.margin_right = Pt(10)
        frame.margin_top = Pt(10)
        first = frame.paragraphs[0]
        first.alignment = PP_ALIGN.LEFT
        run = first.add_run()
        run.text = name
        _set_font(run, 17, True, ACCENT_DARK)
        second = frame.add_paragraph()
        second.alignment = PP_ALIGN.LEFT
        run = second.add_run()
        run.text = role
        _set_font(run, 13, True, ORANGE)
        third = frame.add_paragraph()
        third.alignment = PP_ALIGN.LEFT
        run = third.add_run()
        run.text = desc
        _set_font(run, 11.5, False, GREY)

    _text(slide, 0.67, 3.45, 5.95, 0.4, [("受控场景 B：删掉 libminizip-dev，强制走模型诊断",
                                          {"size": 15, "bold": True, "color": ACCENT_DARK})])
    stats = [
        ("E1", "错误类别"),
        ("0.92", "置信度"),
        ("2.04 s", "诊断耗时"),
        ("15/15", "12-08 画像"),
    ]
    for index, (big, label) in enumerate(stats):
        _card(slide, 0.67 + index * 1.55, 3.95, 1.4, 1.25, big, label)
    _text(
        slide, 6.95, 3.9, 5.6, 2.1,
        [
            ("外发：结构化字段 + 脱敏短片段（≤10 行）：", {"size": 13, "bold": True, "color": DARK}),
            ("错误类别、包名、文件名、行号、选项名，以及经过路径/URL/token 替换的编译器错误行。", {"size": 12, "color": GREY}),
            ("不发源码文件、完整日志、绝对路径；默认 ADAPT_LLM=off。", {"size": 12, "color": GREY}),
            ("每次调用写 audit/llm-calls.jsonl，脱敏命中写 redaction-report.json。", {"size": 12, "color": GREY}),
        ],
        size=12, spacing=1.3,
    )
    _text(slide, 0.67, 5.55, 11.9, 1.4, [
        ("护栏：非 JSON 重试一次即回退；包名不在知识库 → 拒绝并标注“疑似幻觉”；同类错误 3 次 → 带证据升级。",
         {"size": 13, "color": DARK}),
        ("离线回归：ADAPT_LLM=off 跑 full，0 次调用；12-08 画像 15/15，行为与接入前一致。",
         {"size": 13, "color": DARK}),
        ("决策质量：24 条决策，回填 100%、证据完整 100%、一次通过 100%（5 次真实调用，0 回退）。",
         {"size": 13, "color": ACCENT_DARK}),
    ], spacing=1.35)
    _footer(slide, 6)
    _notes(
        slide,
        "模型只出现在两个位置：规划评审和错误诊断。它输出结构化 JSON，不执行任何命令。"
        "执行由 Fixer 做：动作必须在白名单里，包名必须过知识库和 apt 校验，对不上就升级，不猜。"
        "这是场景 B 的实测：删掉 minizip 开发包，模型判 E1、置信度 0.92、两秒返回，"
        "装包后重新编译，当时画像 15 项全过。外发只有结构化字段和脱敏短片段，源码文件和完整日志都不出去。",
    )

    # 6. 结果
    slide = _blank_slide(prs)
    _title(slide, "装得上、起得来、能核", "结果")
    rows = [
        ["项", "结果"],
        ["构建", "373 个目标，117.6 s，-j2，Release"],
        ["产物", "keepassxc_2.7.4-1kylin1_amd64.deb，4,782,948 B，58 个文件"],
        ["安装", "dpkg -i 成功"],
        ["启动", "KeePassXC 2.7.4-snapshot"],
        ["依赖闭包", "ldd_missing = []"],
        ["软件画像", "核心 10/10 + GUI 5/5（59 个界面文件、12 窗口、81 动作、53 个运行时库）"],
        ["通用化", "5 / 5 项目：KeePassXC / jq / libmpdclient / lz4 / zlib"],
        ["无人值守", "0 次人工干预（工具不读取 stdin）"],
        ["适配报告", "8 章 + 附录 G 评分点映射"],
    ]
    _table(slide, rows, 0.67, 1.5, 7.55, 4.9, [1.8, 5.6], font=12)
    _text(slide, 8.55, 1.55, 4.1, 0.4, [("三重验证", {"size": 17, "bold": True, "color": ACCENT_DARK})])
    checks = [
        ("deb 可解析", "dpkg-deb -I 通过"),
        ("能安装", "dpkg -i 退出码 0"),
        ("能启动", "版本号有输出"),
        ("依赖完整", "0 个缺失库"),
    ]
    for index, (title, desc) in enumerate(checks):
        y = 2.05 + index * 1.05
        badge = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.55), Inches(y), Inches(0.42), Inches(0.42))
        _no_style(badge)
        badge.fill.solid()
        badge.fill.fore_color.rgb = RGBColor(0x75, 0xBD, 0x42)
        badge.line.fill.background()
        frame = badge.text_frame
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.margin_left = Pt(0)
        frame.margin_right = Pt(0)
        frame.margin_top = Pt(0)
        frame.margin_bottom = Pt(0)
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        run = paragraph.add_run()
        run.text = "✓"
        _set_font(run, 12, True, WHITE)
        _text(slide, 9.1, y - 0.05, 3.5, 0.85, [
            (title, {"size": 14, "bold": True, "color": DARK}),
            (desc, {"size": 11.5, "color": GREY}),
        ], spacing=1.1)
    _footer(slide, 7)
    _notes(
        slide,
        "结果不是“编出一个文件”。deb 用 dpkg-shlibdeps 从二进制反推依赖；装进去，能启动，版本号打出来；"
        "依赖闭包零缺失；现行画像是核心 10/10 加界面 5/5。右边四个勾是验收口径：能解析、能安装、能启动、依赖完整。"
        "任何一项不满足，报告里就不会写 PASS。同一套流程在五个项目上复现，"
        "zlib 还自动用 Replaces 处理了与系统包的文件冲突。"
        "整个流程 0 次人工干预：工具不读取 stdin，状态里也记录了这一点。",
    )

    # 7. 可复现
    slide = _blank_slide(prs)
    _title(slide, "同一输入，两次一致", "可复现")
    rows = [
        ["检查", "第一轮", "第二轮", "判定"],
        ["构建目标", "373", "373", "OK"],
        ["构建耗时", "125.147 s", "125.930 s", "OK（差 0.6%）"],
        ["deb 大小", "4,783,404 B", "4,780,288 B", "OK（差 0.065%）"],
        ["画像", "15 / 15", "15 / 15", "OK"],
        ["安装 / 版本 / 依赖", "通过", "通过", "OK"],
        ["11 项对比", "0 阻断", "0 警告", "OK"],
    ]
    _table(slide, rows, 0.67, 1.5, 11.9, 3.1, [3.2, 3.1, 3.1, 2.5], font=13)
    _text(slide, 0.67, 4.85, 5.9, 1.9, [
        ("输入指纹一致", {"size": 15, "bold": True, "color": ACCENT_DARK}),
        ("源码哈希、工具版本、环境清单、参数、模型开关，五项完全一致；不一致则拒绝比较与续跑。",
         {"size": 12, "color": GREY}),
    ], spacing=1.3)
    _text(slide, 6.85, 4.85, 5.7, 1.9, [
        ("断点续跑", {"size": 15, "bold": True, "color": ACCENT_DARK}),
        ("同目录再跑一次，跳过配置、编译、打包等 7 步，每条跳过都写进决策日志。",
         {"size": 12, "color": GREY}),
    ], spacing=1.3)
    _text(slide, 0.67, 6.55, 11.9, 0.4, [
        ("不承诺 deb 字节级一致：包内含构建时间。承诺的是控制字段、文件清单、大小与画像。",
         {"size": 12, "color": ORANGE}),
    ])
    _footer(slide, 8)
    _notes(
        slide,
        "两轮都从同一个干净快照还原，不是同一环境连跑。11 项检查 0 阻断 0 警告。"
        "deb 大小差万分之六，耗时差 0.6%，都在噪声范围内。"
        "两个 deb 的 SHA256 不同，我们如实说明：包里嵌了构建时间，不承诺字节级复现；"
        "承诺的是控制字段、文件清单、大小和画像一致。",
    )

    # 8. 证据链
    slide = _blank_slide(prs)
    _title(slide, "每个数字都能指到文件", "证据")
    _text(slide, 0.67, 1.45, 5.6, 0.4, [("报告：8 章", {"size": 16, "bold": True, "color": ACCENT_DARK})])
    chapters = [
        "1 软件与目标环境", "2 方法与流程", "3 依赖分析", "4 构建、打包与产物",
        "5 软件画像", "6 可复现性", "7 智能体与合规", "8 限制与后续",
    ]
    _text(slide, 0.67, 1.9, 5.4, 2.6, [("· " + item, {"size": 13, "color": DARK}) for item in chapters], spacing=1.35)
    _text(slide, 0.67, 4.8, 5.6, 0.4, [("命令：三条", {"size": 16, "bold": True, "color": ACCENT_DARK})])
    code = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.67), Inches(5.2), Inches(5.9), Inches(1.45))
    _no_style(code)
    code.fill.solid()
    code.fill.fore_color.rgb = RGBColor(0xF5, 0xF6, 0xF8)
    code.line.color.rgb = RGBColor(0xD9, 0xDC, 0xE2)
    code.adjustments[0] = 0.05
    frame = code.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_left = Pt(12)
    frame.margin_top = Pt(10)
    for index, line in enumerate([
        "bash run.sh bootstrap --src … --profile full",
        "bash run.sh --src … --adapt --yes --install-deb",
        "python3 scripts/selftest.py --a … --b …",
    ]):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = PP_ALIGN.LEFT
        run = paragraph.add_run()
        run.text = line
        _set_font(run, 10.5, False, RGBColor(0x33, 0x33, 0x33))

    _text(slide, 6.85, 1.45, 5.7, 0.4, [("证据：按轮次归档", {"size": 16, "bold": True, "color": ACCENT_DARK})])
    evidence = [
        ("state.json", "阶段状态、输入指纹、耗时、deb"),
        ("plan.json", "构建参数与特性开关"),
        ("verify.json", "安装、版本、desktop、依赖闭包"),
        ("software-profile.json", "core + GUI 画像"),
        ("decision-log.jsonl", "决策五元组，结果已回填"),
        ("audit/llm-calls.jsonl", "调用审计，无源码无密钥"),
        ("selftest/selftest.md", "11 项对比结果"),
        ("runs/2026-12-14-release/", "五项目矩阵；编排已收敛为一条"),
    ]
    for index, (name, desc) in enumerate(evidence):
        y = 1.9 + index * 0.6
        _text(slide, 6.85, y, 2.45, 0.4, [(name, {"size": 11.5, "bold": True, "color": DARK})])
        _text(slide, 9.35, y, 3.3, 0.55, [(desc, {"size": 10.5, "color": GREY})], spacing=1.0)
    _footer(slide, 9)
    _notes(
        slide,
        "左边是报告结构，八章；下面三条命令就是全部操作。右边是证据目录：报告里的每个数字，"
        "都能顺着这里找到 JSON 或日志。比如画像在 software-profile.json，"
        "决策五元组在 decision-log.jsonl，两次对比在 selftest.md。"
        "通用化的证据按项目归档。12 月 12 日对照 0 差异后只留一条编排路径，失败交接有独立目录。",
    )

    # 9. 边界与后续
    slide = _blank_slide(prs)
    _title(slide, "把边界说清楚，比多报一个数字更重要", "边界")
    _panel(
        slide, 0.67, 1.5, 5.6, 3.0, "没有承诺的",
        [
            "• deb 字节级可复现（包内含构建时间）",
            "• GUI 运行时控件树（画像为静态解析）",
            "• OOM 真机触发（降并发仅单测覆盖）",
            "• 干净快照是裸系统（10-clean 含工具链）",
            "• GUI 自动化测试（属决赛范围）",
        ],
        color=ORANGE,
    )
    _panel(
        slide, 7.07, 1.5, 5.6, 3.0, "下一步",
        [
            "• 依赖知识库继续扩充，减少 unknown",
            "• 重试 / OOM 做成可回放的受控场景",
            "• 覆盖更多构建系统与源码布局",
            "• 把画像扩展到运行时控件树",
            "• 决赛：用例生成 + GUI 无人值守",
        ],
    )
    bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.67), Inches(4.8), Inches(11.9), Inches(1.15))
    _no_style(bar)
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()
    bar.adjustments[0] = 0.15
    frame = bar.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    run = paragraph.add_run()
    run.text = "不是成功编译了一次，而是每次都能复现地编译成功。"
    _set_font(run, 20, True, WHITE)
    _text(slide, 0.67, 6.1, 11.9, 0.4, [("谢谢，欢迎提问", {"size": 14, "color": GREY})], align=PP_ALIGN.CENTER)
    _footer(slide, 10)
    _notes(
        slide,
        "最后说边界：不承诺字节级复现、不做 GUI 运行时抓取、OOM 降并发只有单测、基线不是裸系统。"
        "这些都在报告里写清楚了。下一步继续扩充依赖知识库与构建系统覆盖，把失败样本做成可回放场景。"
        "不支持的输入不会假装成功：失败阶段会产出 escalate.json，写清卡点、证据与下一步。"
        "一句话收尾：我们不是成功编译了一次，而是每次都能复现地编译成功。谢谢。",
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
    parser.add_argument("--out", default="docs/复赛/答辩.pptx")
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
