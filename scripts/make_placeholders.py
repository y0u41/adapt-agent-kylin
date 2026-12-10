# -*- coding: utf-8 -*-
"""为还没有截图的位置生成占位图，保证文档排版先定稿。

用法：
    python scripts/make_placeholders.py           # 只补缺失的文件
    python scripts/make_placeholders.py --force   # 全部重画（会覆盖已放入的真实截图）

真实截图到位后，直接用它覆盖同名文件即可，不需要改 Markdown。
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "初赛" / "技术方案" / "assets"

# 文件名 -> (标题, 副标题)
PLACEHOLDERS = {
    "fig-5-1-first-failure.png": (
        "待插入截图：E-03 干净环境首处失败（Qt5 缺失）",
        "裁剪为 16:9，画面需包含命令、CMakeLists.txt:479 与 EXIT=1",
    ),
    "fig-5-2-configure-ok.png": (
        "待插入截图：E-04 受控修复后配置通过",
        "裁剪为 16:9，画面需包含 -- Configuring done / -- Generating done",
    ),
}


def make(name: str, title: str, note: str, force: bool):
    path = OUT / name
    if path.exists() and not force:
        print(f"skip  {name}（已存在）")
        return

    fig, ax = plt.subplots(figsize=(5.9, 3.32))  # 11 cm x 6.2 cm
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

    ax.add_patch(Rectangle(
        (1, 1), 98, 98, fill=True, facecolor="#F7F7F7",
        edgecolor="#BFBFBF", linewidth=1.4, linestyle=(0, (6, 4)),
    ))
    ax.text(50, 58, title, ha="center", va="center", fontsize=9.5,
            color="#595959", fontweight="bold")
    ax.text(50, 42, note, ha="center", va="center", fontsize=7.5,
            color="#808080")

    fig.savefig(path, dpi=300, facecolor="white")
    plt.close(fig)
    print(f"make  {name}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    force = "--force" in sys.argv
    for name, (title, note) in PLACEHOLDERS.items():
        make(name, title, note, force)

