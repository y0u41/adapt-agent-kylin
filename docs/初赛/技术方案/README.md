# 技术方案文档（初赛）

> 交付物：PDF / Word，初赛核心材料之一。
> 正文结构对齐赛题要求：**问题分析 → 总体架构 → 技术选型 → 验证思路**。
> 参考体例：`D:\MWORKS.Syslab_2026b_Windows\通信软件开发训练课程设计报告.docx`
> （封面 → 摘要/关键词 → 目录 → 分章 → 参考文献 → 附录术语表）。

## 文件

| 文件 | 作用 | 是否手改 |
|---|---|---|
| `技术方案.docx` | **当前主文件**，格式以此为准 | ✅ 直接改 |
| `技术方案.pdf` | 由 docx 导出，用于预览与提交 | ❌ 会被覆盖 |
| `技术方案.md` | 内容已与 docx 同步（2026-11-28） | ✅ 可改内容 |
| `技术方案.md.bak` | 同步前的旧底稿 | 确认后可删 |
| `技术方案.before-format.docx` | 套版式前的备份 | 确认后可删 |
| `assets/` | 图片与截图（图 2-1/2-2 示意图、图 5-1/5-2 证据图） | 覆盖占位即可 |
| `evidence/` | E-01～E-05 原始截图（表 5-3 引用） | 只增不改 |
| `技术方案.before-g1.docx` | 写入 G1 实测数据前的备份 | 确认后可删 |

> 内容以 docx 为准、`技术方案.md` 与之保持一致；
> **格式**以 docx 为准（封面下划线、目录样式是手工调整的，重新生成会变）。

## 重新生成

> **当前状态（2026-11-30 起）：docx 已由作者手工定稿，正文与目录格式不再由脚本生成。**
> **不要运行 `build_doc.py` 或 `format_docx.py`**，它们会覆盖手工排版。
> 只改内容时，用 python-docx 就地改字（沿用原 run 的格式），然后：

```powershell
# 只更新目录页码并导出 PDF，不改任何字体/缩进/行距
powershell -ExecutionPolicy Bypass -File scripts/export_pdf_keepformat.ps1 `
    -Docx "docs/初赛/技术方案/技术方案.docx"
```

`export_pdf_keepformat.ps1` 只做 `UpdatePageNumbers()`（不重建目录条目），
所以字号、缩进、加粗全部保持手工状态。**不要再用 `export_pdf.ps1`**——
它会重设目录字号与缩进。

## 反向同步（docx -> Markdown）

```powershell
python scripts/docx_to_md.py "docs/初赛/技术方案/技术方案.docx" "docs/初赛/技术方案/技术方案.md"
```

## 版式（手工定稿，脚本只做检查）

`format_docx.py` 仍保留，但只用于 `--check` 或从零重建时的参考，不再对定稿 docx 执行：

| 对象 | 规格 |
|---|---|
| 一级标题 | 黑体 三号(16pt) 加粗，缩进左右 0，段前后 0，行距 1.5 |
| 二级标题 | 黑体 小三(15pt) 加粗，缩进左右 0，段前后 0，行距 1.5 |
| 正文 | 宋体/Times 四号(14pt)，缩进左右 0，首行 2 字符，段前后 0，行距 1.5 |
| 图片 | 居中，无缩进 |
| 题注 | 黑体 五号(10.5pt)，居中 |
| 表格 | Table Grid，10 pt，表头加粗，无底纹 |
| 代码块 | Consolas 10 pt，单倍行距，左缩进 2 字符 |
| 参考文献 | 悬挂缩进 2 字符 |

封面、目录不在此规格内（目录格式由 Word 主题与手工设定决定）。

当前产物：**18 页**（封面、摘要、目录、4 张图、13 张表、10 条证据记录）。

## 页眉页脚与分页

| 项 | 取值 |
|---|---|
| 页眉 | 右侧灰字标题 + 细线 |
| 页脚 | 居中页码，封面不显示 |
| 分页 | 参考文献接在正文后（第 16 页）；附录用"段前分页"，不插分页符（避免空白页） |

## 证据清单（12-05 复测后）

正文已无 `【待补】`；表 5-5 的"未启用 / 未做"是本阶段如实标注，不是缺数据。
E-01/E-02/E-04/E-05 为 12-04/12-05 复测；E-03/E-06…E-10 为 11-30 采集。逐张状态见 `evidence/README.md`。

| 编号 | 采集 | 内容 | 文件 | 阶段 |
|---|---|---|---|---|
| E-01 | 12-05 | 环境预检 READY（PASS=15 / FAIL=0；8 vCPU / 3 GB） | `evidence/E-01-preflight.png` | G1 ✅ |
| E-01b | 12-04 | 依赖已装时的预检 NOT READY（历史补充） | `evidence/E-01b-preflight-after-deps.png` | 复测 ℹ️ |
| E-02 | 12-04 | 源码 SHA256 与固定值一致 | `evidence/E-02-sha256.png` | G1 ✅ |
| E-03 | 12-05 | 首处失败：`CMakeLists.txt:479`、Qt5 缺失、`EXIT=1` | `evidence/E-03-first-failure.png` | G1 ✅ |
| E-04 | 12-04 | 修复后配置通过 | `evidence/E-04-configure-ok.png` | G1 ✅ |
| E-05 | 12-04 | 环境报告（8 vCPU / 3.8 GB / Qt 5.12.12） | `evidence/E-05-vm-report.png` | G1 ✅ |
| E-06 | 11-30 | 场景 B 缺 minizip | `evidence/E-06-keeshare-missing.png` | G2 ✅ |
| E-07 | 11-30 | 场景 B 修复后通过 | `evidence/E-07-keeshare-ok.png` | G2 ✅ |
| E-08 | 11-30 | 场景 C 缺 gcovr | `evidence/E-08-coverage-missing.png` | G2 ✅ |
| E-09 | 12-05 | 两次运行比对（9 项 PASS；哈希 `253abd…`） | `evidence/E-09-semantic-compare.png` | G3 ✅ |
| E-10 | 12-05 | 两次运行现场（EXIT、1101 目标、时间戳） | `evidence/E-10-two-runs.png` | G3 ✅ |

> **G3 已闭环**：12-05 用新包 + minizip 复跑，`blocking=1`、11 个包、9 项版本、
> `deps-diff` 哈希 `253abd5135699997`，compare PASS 9/0/1；E-09/E-10 已重拍，
> `artifacts/g3/g3-out.tar.gz` 已重打。
>
> **G1 证据已闭环**：E-01（12-05 READY）与 E-03（12-05，含 479 行与 `EXIT=1`）均已重拍成功；
> E-02/E-04/E-05 为 12-04 复测；E-06…E-10 为 11-30 证据。

## 图片清单

| 文件 | 内容 | 状态 |
|---|---|---|
| `assets/fig-2-1-architecture.drawio` | 四层架构源文件（drawio） | 已生成 |
| `assets/fig-2-1-architecture.png` | 四层架构与数据流 | 已导出 |
| `assets/fig-2-2-state-machine.drawio` | 运行状态机源文件（drawio） | 已生成 |
| `assets/fig-2-2-state-machine.png` | 运行状态机 | 已导出 |
| `assets/fig-5-1-first-failure.png` | 干净环境首处失败（Qt5） | 实拍截图 |
| `assets/fig-5-2-configure-ok.png` | 受控修复后配置通过 | 实拍截图 |

示意图统一按 `docs/tech.drawio` 的 drawio 视觉规范：
`scripts/make_flowcharts.py` 生成 `.drawio` 源文件，`scripts/render_drawio.py` 导出 PNG；
`scripts/make_figures.py` 保留为兼容入口。证据图按 15 cm 成品宽度裁剪，保留命令与关键报错行。

## 写作约定

1. **先引用后出现**：正文先写"如表 1-1 所示"，表格紧跟其后。
2. **不写没有出处的数字**：所有耗时、版本、指标都必须来自 G1/G2/G3 的日志。
3. **删形容词不删数据**：页数超了先删"非常/显著/大幅"。
4. **注释不进 Word**：`<!-- -->` 里的写作提示不会被导出。
5. 每章开头不要写"本章将介绍…"，直接给结论。

## 章节与评分对照

| 章节 | 页数 | 对应评分项（百分制） |
|---|---|---|
| 摘要 | 1 | 第一印象 |
| 1 问题分析 | 2 | 问题理解 20 |
| 2 总体方案 | 3 | 总体架构 30 |
| 3 技术选型 | 1.5 | 架构合理性 |
| 4 关键技术 | 2.5 | 架构 30 + 创新 10 |
| 5 验证方案与结果 | 3.5 | 可复现性 30 |
| 6 演进路径 | 0.5 | 阶段衔接 |
| 7 风险与应对 | 0.5 | 可行性 |
| 参考文献 / 附录 | 1.5 | 文档规范 10 |
