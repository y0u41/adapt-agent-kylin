# 项目进度（2026-12-11）

> 一页看清：做到哪、证据在哪、还差什么。
> 详细计划见 `plans/`；环境重建见 `重建/执行手册.md`；证据索引见 `runs/README.md`。

## 1. 赛程状态

| 阶段 | 状态 | 说明 |
|---|---|---|
| 初赛 | ✅ 已提交 | 技术方案、G1–G3 证据、8:55 视频均已提交 |
| 复赛 | 🔄 备战中 | **线下赛，不提交视频**；工具、报告、自测、答辩材料已就绪 |
| 决赛 | ⏳ 未开始 | 任务书未到，预研见 `plans/决赛预研.md` |

## 2. 工具与验收（当前值）

| 项 | 值 |
|---|---|
| 工具版本 | `0.3.0`（源码在 `src/adapt_agent/`，一键入口 `run.sh`） |
| 目标软件 | KeePassXC 2.7.4（源码哈希 `5d3ba02e…`） |
| 平台 | 银河麒麟 V10 SP1（X86），3.8 GB 内存 + 4 GB swap |
| bootstrap | `ready=True`，`failures=[]`，补装 5 个包 |
| env-manifest | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` |
| full 构建 | `status=ok`，画像 **15/15**，`ldd_missing=[]`，报告 8 章 |
| `.deb` | 约 4.78 MB；`install_ok=true`，版本 `KeePassXC 2.7.4-snapshot` |
| 一致性 | 严格 A/B 对比 11 项，0 FAIL；重建后 manifest 哈希一致 |
| 单元测试 | 235 项，`pytest` 全绿；mypy 门禁通过 |

## 3. 环境状态

| 快照 | 内容 | 用途 |
|---|---|---|
| `01-clean-install` | 系统 + 桌面，无工具链 | 一切起点 |
| `01b-toolchain` | gcc/cmake/ninja；无 Qt/Botan | 初赛场景 A |
| `02-core-deps` | Qt/Botan/argon2/zlib/qrencode；无 minizip/gcovr | 初赛 B/C、G3 |
| `10-clean` | 由 `02-core-deps` 清理后重拍 | **复赛唯一基线** |

复赛每轮从 `10-clean` 还原；不保留 bootstrap/min/full 里程碑快照。
2026-12-10 已在重建的 `10-clean` 上完整跑通 bootstrap + full，证据见
`runs/2026-12-10-rebuild/`。

## 4. 交付物清单

| 交付物 | 位置 | 状态 |
|---|---|---|
| 工具与源码 | `run.sh`、`src/adapt_agent/`、`skill/` | ✅ |
| 一键说明 | `README.md` | ✅ |
| 适配报告（8 章） | `复赛/适配报告.pdf`（`.docx` 可编辑） | ✅ |
| 统一镜像自测 | `复赛/统一镜像自测.pdf` | ✅ |
| 答辩材料 | `复赛/答辩.pdf`（`.pptx` 同目录） | ✅ |
| 提交清单 | `复赛/提交清单.md` | ✅ |
| 运行证据 | `runs/2026-12-09-clean-ab/`、`runs/2026-12-10-rebuild/` | ✅ |
| 通用化证据 | `runs/2026-12-11-jq/`、`-libmpdclient/`、`-lz4/`、`-zlib/` | ✅ |
| 失败交接证据 | `runs/2026-12-12-escalate/` | ✅ |
| 智能体证据 | `runs/2026-12-08-m2/` | ✅ |

## 5. 剩余工作（线下赛）

1. 按 `复赛/提交清单.md` 做一次线下提交物核对（U 盘/现场机）；
2. 现场演示脚本彩排：`10-clean` → bootstrap → full → 验收（约 50–70 分钟，不剪辑）；
3. 答辩稿与 PPT 过一遍，确认无“视频/线上提交”表述；
4. （可选）从 `10-clean` 再跑一轮 A/B 自测，更新 `runs/`；已有归档可先沿用。

## 6. 通用化 v0.4（进行中）

| 项 | 状态 |
|---|---|
| 目标 | C/C++ + CMake/Autotools/Meson/Make + `.deb` |
| 验收 | 5 项目 ≥4 成功、0 人工干预；失败必须 `escalate` |
| 节奏 | 2026-12-11 启动，2027-02-08 冻结 |
| M0 | 已完成：包名/版本/报告通用化 |
| M1 | ✅ 完成：分层 + 双引擎 + resolver/validator/reporting，VM 全链路 parity 通过 |
| M2 | ✅ jq 1.7.1 端到端通过；证据已归档 `runs/2026-12-11-jq/` |
| M3 | ✅ Meson（libmpdclient 2.20）与 Make（lz4 1.9.4）端到端通过；画像补 upstream 元数据/库依赖 |
| M4 | ✅ `escalate.json` 已接入 adapt/bootstrap 与报告；两次负向验证通过（`runs/2026-12-12-escalate/`） |

### 6.1 五项目矩阵（2026-12-11）

| # | 项目 | 构建系统 | 类型 | 结果 | `.deb` | 画像核心 | 证据 |
|---|---|---|---|---|---|---|---|
| 1 | KeePassXC 2.7.4 | CMake | GUI | ✅（12-10 基线） | 4.78 MB | 15/15（旧口径） | `runs/2026-12-10-rebuild/` |
| 2 | jq 1.7.1 | Autotools | CLI | ✅ | 1.9 MB | 6/15（旧口径） | `runs/2026-12-11-jq/` |
| 3 | libmpdclient 2.20 | Meson | 库 | ✅ | 120 KB | 8/9 | `runs/2026-12-11-libmpdclient/` |
| 4 | lz4 1.9.4 | Make | CLI + 库 | ✅ | 167 KB | 8/9 | `runs/2026-12-11-lz4/` |
| 5 | zlib 1.3.1 | CMake | 库 | ✅ | 98 KB | 8/9 | `runs/2026-12-11-zlib/` |

- 5/5 成功（验收要求 ≥4），全部无人工干预；
- 未取到的画像字段统一是 `vendor`（非 GUI 项目没有 AppStream `developer_name`，不猜）；
- zlib 额外验证了文件归属冲突处理：control 声明 `Replaces: zlib1g-dev`，`install_ok=true`；
- **待办**：KeePassXC 需在 v0.4 代码上复跑一次（12-31 新旧对齐检查点），并把画像切到 core/GUI 口径。

> 详细决策与支持矩阵见 `plans/通用化路线.md`；矩阵缩水必须在本文件记录原因。

## 7. 目录结构

```text
.
├─ README.md              一键说明
├─ AGENTS.md              协作约定
├─ run.sh                 一键入口
├─ src/adapt_agent/       工具源码
├─ skill/                 智能体 Skill
├─ tests/                 单元测试
├─ scripts/               构建、验证、出包脚本
├─ docs/
│  ├─ README.md           文档索引
│  ├─ STATUS.md           本文件
│  ├─ PRD.md / Tech_Design.md / AGENTS.md / Build.md / decisions.md
│  ├─ plans/              阶段计划
│  ├─ runs/               运行证据
│  ├─ 初赛/               初赛方案、G1/G3、视频脚本（历史）
│  ├─ 复赛/               报告、自测、答辩、清单、执行卡
│  ├─ 重建/               环境重建手册与配置
│  └─ 参考资料/           赛题与项目原件
├─ artifacts/             构建产物（不入库）
├─ dist/                  提交包（不入库）
└─ sources/               目标软件源码包（不入库）
```
