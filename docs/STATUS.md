# 项目进度（2026-12-25）

> 一页看清：做到哪、证据在哪、还差什么。
> 详细计划见 `plans/`；环境重建见 `重建/执行手册.md`；证据索引见 `runs/README.md`。

## 1. 赛程状态

| 阶段 | 状态 | 说明 |
|---|---|---|
| 初赛 | ✅ 已提交 | 技术方案、G1–G3 证据、8:55 视频均已提交 |
| 复赛 | ✅ 材料已齐（待发送） | 已进入复赛；线下答辩（12-30）。2026-12-26 完成完整运行视频录制并压缩（14:22.40，175,104,978 B，1920×1080 H.264/AAC）后重新生成最终整包；12-28 18:00 前发送（仅一次） |
| 决赛 | ⏳ 未开始 | 任务书未到，预研见 `plans/通用化与决赛.md` 第 4 节 |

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
| 单元测试 | 300 项：299 项通过（1 项平台用例仅 Linux 运行跳过），`pytest` 全绿；mypy 门禁通过（2026-12-25 本机） |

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
| 适配报告 | `复赛材料/适配报告.pdf`（`docs/复赛/适配报告.md`） | ✅ 12-25 重导：§0 现行发布轮摘要 + 8 章基线 + 附录 A–G，23 页 |
| 统一镜像自测 | `复赛材料/统一镜像自测.pdf`（`docs/复赛/统一镜像自测.md`） | ✅ |
| 答辩材料 | `复赛材料/答辩.pdf` / `答辩.pptx`（讲稿 `docs/复赛/答辩PPT.md`） | ✅ 12-25 重导，9 页，测试口径 299 项通过 |
| 完整运行视频 | `复赛材料/运行视频_复赛.mp4`（脚本 `docs/复赛/运行视频脚本.md`） | ✅ 12-26 录制并压缩：14:22.40、175,104,978 B（167.0 MiB，<200 MB）、1920×1080、H.264/AAC，SHA256 `3d8ff14f…` |
| 最终提交整包 | `dist/基于AI智能体的开源软件编译适配与自动化测试工具-Adapt-Agent-行则无隅-唐明宇-18748812367-复赛材料.zip` | ✅ 12-26 已生成（含视频） |
| 提交清单 | `复赛/提交清单.md` | ✅ |
| 运行证据 | `runs/2026-12-09-clean-ab/`、`runs/2026-12-10-rebuild/`、`runs/2026-12-14-release/`（含原始 JSON/JSONL/日志） | ✅ 12-25 恢复并随作品包交付 |
| 发布轮证据 | `runs/2026-12-14-release/`（五项目 5/5） | ✅ |
| 通用化证据 | `runs/2026-12-11-jq/`、`-libmpdclient/`、`-lz4/`、`-zlib/` | ✅ |
| 失败交接证据 | `runs/2026-12-12-escalate/` | ✅ |
| 智能体证据 | `runs/2026-12-08-m2/` | ✅ |

## 5. 剩余工作（线下赛）

1. ✅ KeePassXC 在 `10-clean` 上按 v0.4 复跑通过（12-31 检查点提前达成，见 `runs/2026-12-12-keepassxc-v04/`）；
2. 按 `复赛/提交清单.md` 做一次线下提交物核对（U 盘/现场机）；
3. 现场演示脚本彩排：`10-clean` → 配免密 sudo → bootstrap → full → 验收（实测 full 约 156 s（构建 117.6 s），整轮约 6–8 分钟）；
4. 答辩口径已对齐 12-14 证据（`docs/复赛/答辩速查.md`）；现场仍需过一遍 PPT；
   **补录完整运行视频（MP4，≤15 分钟）**，并按 `复赛须知` 把全部材料打成一个压缩包（12-28 18:00 前）。
5. ✅ `--engine=legacy` 对照已跑，0 差异；把结论写进答辩材料。

### 5.1 负责人复核后的待办（2026-12-12）

> 依据 `docs/audits/项目全面检查.md` 第二部分（12-12 复核）；计划见 `docs/plans/复赛计划.md`。
> 2026-12-14 现行复检见同文件第一部分（84/100，可交付，赛前不重构）。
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

> 本机测试（2026-12-25）：Windows 300 项（299 通过，1 项仅 Linux 的符号链接用例跳过）。
> 12-14 历史记录：Windows 289 项（288 通过）；WSL 283 项（281 通过，2 项因可选文档依赖跳过）。本轮未重跑 WSL。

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

> 详细决策与支持矩阵见 `plans/通用化与决赛.md`；矩阵缩水必须在本文件记录原因。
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
│  ├─ plans/              阶段计划与整理记录
│  ├─ audits/             项目全面检查
│  ├─ runs/               运行证据摘要
│  ├─ 初赛/               初赛归档（技术方案、执行与证据、视频脚本）
│  ├─ 复赛/               报告、自测、答辩、速查、须知、清单
│  ├─ 重建/               环境配置指南与重建执行手册
│  └─ 参考资料/           赛题与项目原件
├─ artifacts/             构建产物（不入库）
├─ dist/                  提交包（不入库）
└─ sources/               目标软件源码包（不入库）
```

## 8. 2026-12-25 终审与交付加固（历史记录；最新状态见 §9）

> 计划与验收：`docs/plans/复赛终审与交付加固.md`；决策见 `docs/decisions.md` ADR-0021。

- **证据链恢复**：`docs/runs/` 由 31 个摘要恢复为 413 个文件（2.1 MB），含 12-14 发布轮五项目的
  原始 `state.json` / `decision-log.jsonl` / `logs/*.log` / `software-profile.json` / `verify.json` 与
  12-08 M2 的 `audit/llm-calls.jsonl`。`docs/runs/README.md` 改为“摘要 + 原始证据”政策；
  `.gitignore` 只排除可重建的 `build/`、`stage/`、`dist/`。
- **作品包重打**：`复赛材料/adapt-agent-submit.zip` 454 个文件 + `MANIFEST.json`（解压 2.35 MB，
  压缩 0.85 MB），原始过程日志/决策/画像/验证与 LLM 审计均在包内。
- **提交校验升级**：`scripts/check_submit_materials.py` 现在解析包内 `state.json`、`verify.json`、
  `software-profile.json`、`decision-log.jsonl`、`package-deps.log` 与 LLM 审计并核对关键字段；
  最终整包命名补上作品完整名称 `Adapt-Agent`（`...-Adapt-Agent-行则无隅-唐明宇-...-复赛材料.zip`），
  并检测“整包早于当前材料”的过期情况。缺视频时仍明确失败、不生成整包。
- **适配报告**：新增 §0「现行版本执行摘要（v0.4.0，2026-12-14 发布轮）」并置于首页；第 1–8 章保留
  0.3.0 A/B 基线（`selftest` 原始 JSON 已恢复）；附录 F/G 同步现行口径。2026-12-25 重导 PDF：
  23 页、4,614,564 B、SHA256 `893af092b7028fd15f6f8e4a31936a2502eb2ed6c5f1dbc3002cf12e7a05ef8a`。
- **答辩材料**：测试口径更新为 299 项通过（另 1 项仅 Linux 跳过）；重导 `答辩.pptx`
  （256,683 B，SHA256 `20a2e71d…`）与 `答辩.pdf`（441,146 B，SHA256 `0f0bc8dc…`），均 9 页。
- **运行视频脚本（2026-12-26 重写）**：按初赛脚本结构改成单向可执行路线——宿主 `vm-materials` →
  还原 `10-clean` → VM 一次性准备 → 自检 → 开录段 1–7（主线约 10:40）→ 可选补录段 8；
  主线用 `bootstrap`（`/data/work/adapt/bootstrap`）+ `adapt`（`/data/work/adapt/full`）两步并显式
  `ADAPT_LLM=off`，不再使用会重复 bootstrap 的 `run.sh all`，不再引用 VM 工具包里没有的 `docs/runs`；
  时间码、硬判据、旁白、防翻车与录完自检齐全。计划见 `docs/plans/复赛视频脚本重写.md`。
  `dist/adapt-bundle.tar.gz`（12-25 21:51）已确认包含本地配置加载代码。
- **LLM 本地配置**：新增 4 项测试覆盖本地配置加载、shell 覆盖优先级、显式环境映射与引号/注释解析；
  打包器新增 `adapt.env` / `.env*` 强制排除；默认 `ADAPT_LLM=off` 不变。
- **LLM 诊断稳健性（2026-12-26）**：场景 B 真实调用 2 次成功但模型误判 E6/rebuild_clean、evidence 缺 line。
  根因是 `_run_diagnosis` 把 bootstrap 的 5 条装包成功记录当作 history；修复为只带 `phase=="diagnose"` 的
  已执行修复，提示词明确 `env.missing_packages` 为当前事实且要求整数 `line`；`_anchor_evidence` 将数字字符串
  行号转 int，并在缺失行号时用 `error.excerpt` 唯一文本匹配回填。新增 2 项回归测试：
  共 302 项（301 通过、1 项仅 Linux 跳过）。新 `adapt-bundle.tar.gz`：123,437 B，SHA256 `f26048ce…78306`。
- **验证**：300 项测试（299 通过、1 跳过）、`mypy`、`check_py38.py`（140 文件 0 问题）、
  `check_docs.py`、`scan_repo.py`（0 命中）、`make_submit_bundle.py --dry-run` 全部通过；
  重打作品包后 `check_submit_materials.py` 仅剩“缺视频 / 未生成最终整包”两项（均需人工录制后完成）。
- **人工待办**：① 在麒麟 VM 按 `docs/复赛/运行视频脚本.md` 录制 MP4 并放入 `复赛材料/`；
  ② 运行 `py -B scripts/check_submit_materials.py --zip`；③ 12-26 18:00 前发回执及身份证压缩包；
  ④ 12-28 18:00 前发最终复赛整包（仅一次）。

## 9. 2026-12-26 录制完成与最终整包

- **运行视频（压缩后提交版）**：`复赛材料/运行视频_复赛.mp4`，**175,104,978 B（167.0 MiB，<200 MB 限制）**，
  SHA256 `3d8ff14fcb48a7e59d93088014af28763a04a4b43ea4fcab674a064df035f4f5`；时长 **14:22.40**（≤15:00），
  **1920×1080 / 30 fps**，H.264 High（libx264，两遍，视频 1549 kb/s）+ AAC LC 48 kHz 立体声（96 kb/s 目标），
  MP4 含 `faststart`。由 OBS 原片（2560×1440，`obs_nvenc_h264_tex`，659,365,492 B，SHA256
  `47560554…2122f`）下采样两遍编码得到；原片保留在 `artifacts/video/运行视频_复赛_原始659MB.mp4`（不入提交包）。
  抽样帧（30 s / 10 min）检查：终端文字与表格清晰可读。
- **补录实测（2026-12-26，主片之后的单独片段）**：真实 LLM 诊断 `E1 missing_system_package`，confidence 0.90，
  `install_package ['libminizip-dev']`；审计 `plan`、`diagnose` 两条均 `status=ok`、`fallback=false`；
  最终 `status=ok`、`install_ok=true`、`KeePassXC 2.7.4-snapshot`。不改 12-14 发布轮 0 次调用口径。
- **最终整包**：由 `py -B scripts/check_submit_materials.py --zip` 生成到 `dist/`，命名
  `基于AI智能体的开源软件编译适配与自动化测试工具-Adapt-Agent-行则无隅-唐明宇-18748812367-复赛材料.zip`；
  大小与 SHA256 以该命令输出和 `dist/最终整包-SHA256.txt` 为准（不写入会进入作品包的文档，避免循环哈希）。
- **2026-12-26 15:15/15:37 收尾同步**：`答辩.pptx` 封面删去“队员：无”，并清理文档属性
  （原模板标题“空白演示”、作者“dx y” → 作品答辩名/团队“行则无隅”；269,141 B，SHA256 `b54dc62a…`）；
  `答辩.pdf` 从最终版 PPTX 重导（439,735 B，9 页，SHA256 `3e1446c3…`，PDF 文本不再含“队员”，属性同步）；
  视频文件名恢复为 `运行视频_复赛.mp4`；`dist/` 最终整包已按当前材料重新生成。
- **提交提醒**：回执及身份证压缩包 12-26 18:00 前发送；最终复赛整包 12-28 18:00 前发送（只能提交一次）。
