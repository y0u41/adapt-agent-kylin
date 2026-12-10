#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""更新技术方案 docx 的 2.2 文案与 2-1/2-2 流程图，保持原有排版。

用法：
    python scripts/update_tech_docx.py

做三件事：
1. 替换 2.2/2.4 的少量正文，保留段落样式；
2. 用 assets/fig-2-1-architecture.png、fig-2-2-state-machine.png 替换 docx 内嵌图；
3. 按新图宽高比更新 docx 图片显示尺寸，避免拉伸。
"""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

from docx import Document
from lxml import etree
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "docs" / "初赛" / "技术方案" / "技术方案.docx"
ASSETS = ROOT / "docs" / "初赛" / "技术方案" / "assets"

REPLACEMENTS = {
    "系统分为四层，自下而上依次是感知层、决策层、执行层与产出层。": (
        "系统由 Orchestrator 编排器与四层组成：感知层、决策层、执行层与证据层。"
        "Orchestrator 负责状态机、预算、超时与人工接管，"
        "按 probe→plan→build→diagnose→repair→verify→report 推进。"
    ),
    "感知层：profiler 解析源码工程，抽取构建系统、依赖声明与特性开关；prober 采集环境快照（已装包、版本、工具链、会话类型）。": (
        "感知层：profiler 解析源码工程，抽取构建系统、依赖声明与特性开关；"
        "prober 采集环境快照（已装包、版本、工具链、会话类型）；"
        "differ 用知识库做五态差异建模。"
    ),
    "决策层：differ 用知识库做五态差异建模；planner 与 diagnoser 是唯二调用大模型的两个角色，分别负责“生成构建计划”与“定位错误根因”。": (
        "决策层：planner 与 diagnoser 是唯二调用大模型的两个角色，"
        "分别负责“生成构建计划”与“定位错误根因”。"
    ),
    "产出层：reporter 汇总前三份 JSON 为人类可读报告；决策日志在复赛接入。": (
        "证据层：reporter 汇总结构化产物为人类可读报告；"
        "decision-log.jsonl、report.md 与原始日志统一落盘，作为可审计证据。"
    ),
    "复用本期四层架构，补齐三块：": "复用本期的 Orchestrator + 四层架构，补齐三块：",
    "主流程为 probe → plan → build → verify → report；build 失败进入 diagnose → fix → rebuild 子循环，单轮只允许一个动作，总轮次上限为 3，超限即 escalate 并输出已完成部分。": (
        "主流程为 probe → plan → build → verify → report；"
        "build 失败进入 diagnose → repair → rebuild 子循环，单轮只允许一个动作，"
        "总轮次上限为 3，超限即 escalate 并输出已完成部分。"
        "Orchestrator 统一控制预算、超时与升级出口。"
    ),
    "主流程为 probe → plan → build → verify → report；build 失败进入 diagnose → fix → rebuild 子循环，单轮只允许一个动作，总轮次上限为 3，超限即 escalate 并输出已完成部分。Orchestrator 统一控制预算、超时与升级出口。": (
        "主流程为 probe → plan → build → verify → report；"
        "build 失败进入 diagnose → repair → rebuild 子循环，单轮只允许一个动作，"
        "总轮次上限为 3，超限即 escalate 并输出已完成部分。"
        "Orchestrator 统一控制预算、超时与升级出口。"
    ),
}

# zip 内路径（word/media/...）与关系目标（media/...）不同，分别映射
MEDIA = {
    "word/media/image1.png": ASSETS / "fig-2-1-architecture.png",
    "word/media/image2.png": ASSETS / "fig-2-2-state-machine.png",
}
RELS_TARGETS = {
    "media/image1.png": ASSETS / "fig-2-1-architecture.png",
    "media/image2.png": ASSETS / "fig-2-2-state-machine.png",
}

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
}


def set_paragraph_text(paragraph, text: str) -> None:
    if not paragraph.runs:
        paragraph.add_run(text)
        return
    paragraph.runs[0].text = text
    for run in paragraph.runs[1:]:
        run.text = ""


def update_text() -> int:
    doc = Document(str(DOCX))
    changed = 0
    for paragraph in doc.paragraphs:
        replacement = REPLACEMENTS.get(paragraph.text.strip())
        if replacement:
            set_paragraph_text(paragraph, replacement)
            changed += 1
    doc.save(str(DOCX))
    print("文案替换:", changed, "处")
    return changed


def update_images() -> None:
    # 先在临时目录组装，成功后再覆盖，避免中途损坏 docx
    tmp = Path(tempfile.mkdtemp(prefix="tech-docx-"))
    rebuilt = tmp / DOCX.name
    with zipfile.ZipFile(DOCX, "r") as src, zipfile.ZipFile(rebuilt, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename in MEDIA:
                data = MEDIA[item.filename].read_bytes()
            elif item.filename == "word/document.xml":
                data = _patch_extents(data)
            dst.writestr(item, data)
    shutil.move(str(rebuilt), str(DOCX))
    print("图片替换:", ", ".join(MEDIA))


def _patch_extents(document_xml: bytes) -> bytes:
    root = etree.fromstring(document_xml)
    rels = _read_rels()
    sizes = {}
    for target, path in RELS_TARGETS.items():
        with Image.open(path) as img:
            sizes[target] = (img.width, img.height)

    for drawing in root.findall(".//w:drawing", NS):
        blip = drawing.find(".//a:blip", NS)
        if blip is None:
            continue
        rid = blip.get("{%s}embed" % NS["r"])
        target = rels.get(rid or "")
        if target not in sizes:
            continue
        width, height = sizes[target]
        extent = drawing.find(".//wp:extent", NS)
        if extent is None:
            continue
        cx = int(extent.get("cx"))
        cy = int(round(cx * height / width))
        extent.set("cx", str(cx))
        extent.set("cy", str(cy))
        for aext in drawing.findall(".//pic:spPr/a:xfrm/a:ext", NS):
            aext.set("cx", str(cx))
            aext.set("cy", str(cy))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _read_rels() -> dict[str, str]:
    with zipfile.ZipFile(DOCX, "r") as z:
        root = etree.fromstring(z.read("word/_rels/document.xml.rels"))
    out = {}
    for rel in root:
        out[rel.get("Id")] = rel.get("Target")
    return out


def main() -> int:
    update_text()
    update_images()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
