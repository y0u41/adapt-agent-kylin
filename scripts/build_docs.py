#!/usr/bin/env python3
"""批量把 Markdown 转成 Word，并可选导出 PDF。

用法：
    python scripts/build_docs.py docs/复赛            # 只生成 docx
    python scripts/build_docs.py docs/复赛 --pdf      # 再调 Word 导出 PDF
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from md_to_docx import convert


def _export_pdf(docx_path: Path) -> Path:
    script = Path(__file__).resolve().with_name("docx_to_pdf.ps1")
    subprocess.run(
        ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script), str(docx_path)],
        check=True,
    )
    return docx_path.with_suffix(".pdf")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Markdown → Word / PDF")
    parser.add_argument("folder", nargs="?", default="docs/复赛")
    parser.add_argument("--pdf", action="store_true", help="用本机 Word 导出 PDF")
    args = parser.parse_args(argv)

    folder = Path(args.folder)
    sources = sorted(folder.glob("*.md"))
    if not sources:
        print("没有找到 Markdown：%s" % folder)
        return 1

    for src in sources:
        docx_path = src.with_suffix(".docx")
        convert(src.read_text(encoding="utf-8")).save(str(docx_path))
        print("docx  %s" % docx_path)
        if args.pdf:
            if sys.platform != "win32":
                print("跳过 PDF：需要 Windows + Word")
                continue
            print("pdf   %s" % _export_pdf(docx_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
