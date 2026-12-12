#!/usr/bin/env python3
"""压缩 Word/PowerPoint 导出的 PDF：子集化字体 + 清理无用对象。

Word 默认导出会给每个字体嵌入较大子集，中文文档常见 4 MB 以上；
`pymupdf.Document.subset_fonts()` 能把它压到原来的 15–20%，文字仍可检索。

用法：
    python scripts/shrink_pdf.py docs/复赛/适配报告.pdf [更多.pdf ...]
    python scripts/shrink_pdf.py --check docs/复赛/适配报告.pdf   # 只报告不覆盖
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:  # pragma: no cover - 缺依赖时给出可执行提示
    raise SystemExit("需要 PyMuPDF：pip install pymupdf")


def shrink(path: Path, check_only: bool = False) -> tuple[int, int]:
    before = path.stat().st_size
    doc = pymupdf.open(str(path))
    try:
        try:
            doc.subset_fonts()
        except Exception:  # noqa: BLE001 - 仅影响压缩率，不影响正确性
            pass
        if check_only:
            return before, before
        tmp = path.with_name(path.name + ".tmp")
        doc.save(str(tmp), garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
    tmp.replace(path)
    return before, path.stat().st_size


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    check_only = "--check" in args
    files = [Path(item) for item in args if not item.startswith("-")]
    if not files:
        print(__doc__)
        return 2
    for path in files:
        if not path.is_file():
            print("跳过（不存在）：%s" % path, file=sys.stderr)
            continue
        before, after = shrink(path, check_only=check_only)
        print(
            "%s  %.2f MB -> %.2f MB%s"
            % (
                path,
                before / 1048576,
                after / 1048576,
                "（仅检查）" if check_only else "",
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
