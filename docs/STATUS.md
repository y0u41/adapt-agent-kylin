# 项目进度（2026-12-14）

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
| 工具版本 | `0.4.0`（源码在 `src/adapt_agent/`，一键入口 `run.sh`） |
| 目标软件 | KeePassXC 2.7.4（源码哈希 `6a578e20…`） |
| 平台 | 银河麒麟 V10 SP1（X86），3.8 GB 内存 + 4 GB swap |
| bootstrap | `ready=True`，`failures=[]`，补装 5 个包（`10-clean` 每次还原后需重配免密 sudo） |
| env-manifest | `38f355ea9fb8b409f527c80ae61b64a113bf610c63079b2f8d44cba40162aa73`（2026-12-14 发布轮，KeePassXC） |
| full 构建 | `status=ok`，117.6 s；画像 **核心 10/10 + GUI 5/5**，`ldd_missing=[]`，报告 8 章 |
| `.deb` | 4,782,948 B；`install_ok=true`，版本 `KeePassXC 2.7.4-snapshot`，Depends 19 项 |
| 一致性 | 与 `2026-12-10-rebuild` 对比：58 文件、Installed-Size、19 项 Depends、CMake 参数一致；manifest 哈希按 ADR-0015 预期变更 |
| 引擎对照 | legacy vs next：0 差异（state/plan/verify/profile/report/decision-log） |
| 发布轮 | v0.4.0 五项目 5/5、全部安装成功（`runs/2026-12-14-release/`） |
| 单元测试 | 288 项通过（1 项平台用例仅 Linux 运行），`pytest` 全绿；mypy 门禁通过 |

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
| 发布轮证据 | `runs/2026-12-14-release/`（五项目 5/5） | ✅ |
| 通用化证据 | `runs/2026-12-11-jq/`、`-libmpdclient/`、`-lz4/`、`-zlib/` | ✅ |
| 失败交接证据 | `runs/2026-12-12-escalate/` | ✅ |
| 智能体证据 | `runs/2026-12-08-m2/` | ✅ |

## 5. 剩余工作（线下赛）

1. ✅ KeePassXC 在 `10-clean` 上按 v0.4 复跑通过（12-31 检查点提前达成，见 `runs/2026-12-12-keepassxc-v04/`）；
2. 按 `复赛/提交清单.md` 做一次线下提交物核对（U 盘/现场机）；
3. 现场演示脚本彩排：`10-clean` → 配免密 sudo → bootstrap → full → 验收（实测 full 约 156 s（构建 117.6 s），整轮约 6–8 分钟）；
4. 答辩口径已对齐 12-14 证据（`docs/复赛/答辩口径.md`）；现场仍需过一遍 PPT，确认无“视频/线上提交”表述；
5. ✅ `--engine=legacy` 对照已跑，0 差异；把结论写进答辩材料。

### 5.1 负责人复核后的待办（2026-12-12）

> 依据 `docs/audits/2026-12-12-负责人复核报告.md`；计划见 `docs/plans/交付加固与结构收敛.md`。
> 2026-12-14 复核见 `docs/audits/2026-12-14-负责人全面检查.md`（84/100，可交付，赛前不重构）。
> 上表"当前值"现统一取自 2026-12-14 修复后的发布轮证据。

交付前必须处理：

- [x] 发布轮 KeePassXC `.deb` 依赖字段残缺：根因是自建 zlib 包遮蔽系统 zlib；
  2026-12-14 清理环境后重跑，Depends 回到 19 项，`package-deps.log` 显示 shlibdeps、无 fallback；
- [x] GitHub CI 连续失败：平台相关测试已修复；最新提交 CI 为绿色；
- [x] 标准流程决策日志为空：bootstrap 的装包/跳过、打包回退、验证阶段 `dpkg -i` 均写入五元组；
  2026-12-14 轮五个项目的日志均非空（2–3 条/项目）；
- [x] 结构收敛：单一编排循环、单一知识库、单一命令执行入口；重复符号、死代码、
  跨模块私有访问均为 0；
- [x] 复核遗留项已处理：重试日志保留（D20）、报告架构/Qt/交互表述（D12–D14）、
  LLM 外发口径（D6）、KYSEC 恢复与卸载说明（D1/D2）、运行日志入库（D10）、
  非 CMake 修复转人工（D19）、仅 `configure.ac` 明确不支持（D18）；
  D4/D5 按计划偏差记录，不阻塞交付；
- [x] 重跑发布轮，按 2026-12-14 证据更新适配报告附录 F、STATUS 和 README 的当前值；
- [ ] 现场彩排一遍并核对 U 盘文件哈希。

> 本机测试：Windows 289 项（288 通过，1 项仅 Linux 的符号链接用例跳过）；
> WSL 283 项（281 通过，2 项因 `docx`/`pptx` 依赖在该环境未安装而跳过——文档生成能力与被测功能无关）。
> 两个环境的差异只来自这两个可选文档依赖，其余用例两侧全绿。

## 6. 通用化 v0.4（已完成，2026-12-12）

| 项 | 状态 |
|---|---|
| 目标 | C/C++ + CMake/Autotools/Meson/Make + `.deb` |
| 验收 | 5 项目 ≥4 成功、0 人工干预；失败必须 `escalate` |
| 节奏 | 2026-12-11 启动，2027-02-08 冻结 |
| M0 | 已完成：包名/版本/报告通用化 |
| M1 | ✅ 完成：分层 + 当时的双引擎对照；0 差异后按 ADR-0016 只留一条编排路径 |
| M2 | ✅ jq 1.7.1 端到端通过；证据已归档 `runs/2026-12-11-jq/` |
| M3 | ✅ Meson（libmpdclient 2.20）与 Make（lz4 1.9.4）端到端通过；画像补 upstream 元数据/库依赖 |
| M4 | ✅ `escalate.json` 双向接入；负向验证通过；依赖知识库扩充到 133 条（apt-cache 验证） |
| M5 | ✅ 双引擎对照 0 差异（`runs/2026-12-12-engine-parity/`）；`ldd` 偶发失败已加重试 |

### 6.1 五项目矩阵（2026-12-14 发布轮）

| # | 项目 | 构建系统 | 类型 | 结果 | `.deb` | 画像核心 | 证据 |
|---|---|---|---|---|---|---|---|
| 1 | KeePassXC 2.7.4 | CMake | GUI | ✅ | 4.78 MB | 核心 10/10 + GUI 5/5 | `runs/2026-12-14-release/kpxc/` |
| 2 | jq 1.7.1 | Autotools | CLI | ✅ | 1.9 MB | 核心 8/9 | `runs/2026-12-14-release/jq/` |
| 3 | libmpdclient 2.20 | Meson | 库 | ✅ | 120 KB | 核心 8/9 | `runs/2026-12-14-release/mpd/` |
| 4 | lz4 1.9.4 | Make | CLI + 库 | ✅ | 167 KB | 核心 8/9 | `runs/2026-12-14-release/lz4/` |
| 5 | zlib 1.3.1 | CMake | 库 | ✅ | 98 KB | 核心 8/9 | `runs/2026-12-14-release/zlib/` |

- 5/5 成功（验收要求 ≥4），全部无人工干预；上表为 **0.4.0 发布轮**结果，源码包哈希与 manifest 在 `runs/2026-12-14-release/`；
- 未取到的画像字段统一是 `vendor`（非 GUI 项目没有 AppStream `developer_name`，不猜）；
- zlib 额外验证了文件归属冲突处理：control 声明 `Replaces: zlib1g-dev`，`install_ok=true`；
- ✅ 12-31 检查点已提前达成：KeePassXC 在 `10-clean` 上按 v0.4 复跑通过，行为与 12-10 基线一致。

> 详细决策与支持矩阵见 `plans/通用化路线.md`；矩阵缩水必须在本文件记录原因。
### 6.2 版本与发布计划

- 2026-12-12 已将 `__version__` bump 到 **0.4.0**，并用 `scripts/final_matrix.sh`
  在 `10-clean` 上重跑五个项目（证据目录 `docs/runs/<发布日期>-release/`）；
- 发布轮会重新生成各项目的 8 章报告；`env-manifest` 的 `tool_version` 随之变化，旧 manifest 需重跑 bootstrap，属预期；
- 冻结前（2027-02-08）不再改动支持矩阵与报告口径，只做缺陷修复与材料打磨。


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
