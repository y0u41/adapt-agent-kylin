<div align="center">

# Adapt Agent

**把开源软件源码，一键变成国产操作系统上可安装的 `.deb`**

从依赖审计、环境门禁、编译打包，到软件画像与 8 章适配报告，全链路可复现。

[![Python](https://img.shields.io/badge/python-3.8%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Kylin](https://img.shields.io/badge/Kylin-V10%20SP1%20%2F%20x86__64-1f6feb)](https://www.kylinos.cn/)
[![Version](https://img.shields.io/badge/version-0.4.0-2ea44f)](https://github.com/y0u41/adapt-agent-kylin/releases/tag/v0.4.0)
[![Tests](https://img.shields.io/badge/tests-299%20passed-brightgreen)](#-实测结果)
[![CI](https://github.com/y0u41/adapt-agent-kylin/actions/workflows/ci.yml/badge.svg)](https://github.com/y0u41/adapt-agent-kylin/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-yellow)](LICENSE)

[快速开始](#-快速开始) · [工作原理](#-工作原理) · [实测结果](#-实测结果) · [文档](#-文档) · [证据](#-证据)

</div>

---

## 📰 News

- **2026-12-25** 负责人终审：恢复 `docs/runs/` 原始过程证据并随 `adapt-agent-submit.zip` 交付；适配报告改为「§0 现行发布轮摘要 + 8 章基线正文」；视频脚本去重、提交材料校验升级。
- **2026-12-14** 修复依赖求解的 zlib 遮蔽问题后重跑发布轮：五项目 5/5，KeePassXC 的 Depends 回到 19 项。
- **2026-12-12** 发布 `v0.4.0`：四种构建系统、五项目矩阵 5/5；负责人复核后开始结构收敛与交付加固，详见 `docs/audits/项目全面检查.md`。
- **2026-12-11** 仓库公开，固定复赛版本标签 `v0.3.0-semifinal`。
- **2026-12-10** 从 `02-core-deps` 重拍 `10-clean` 后完整复跑：bootstrap `ready=True`、画像核心 10/10 + GUI 5/5、8 章报告。
- **2026-12-09** 严格 A/B：两次 clean 运行 11 项对比 0 FAIL（工具版本 0.3）。

## 💡 为什么需要它

在国产操作系统上编译一个陌生开源项目，通常要经历：缺包 → 猜包名 → 装错 → 再编译 → OOM → 改参数。  
这个过程不可复现、不可审计，换一台机器又要重来。

Adapt Agent 把这件事变成一条命令，并且每一步都留下证据：

| 痛点 | 做法 |
|---|---|
| 不知道缺什么依赖 | 从 `CMakeLists.txt`、`pkg_check_modules`、头文件、`thirdparty/` 审计，而不是等报错 |
| 装了包仍编译失败 | `bootstrap` 门禁：包、头文件、命令、swap、源码逐项校验，不通过就拒绝编译 |
| 换台机器结果不同 | `env-manifest` 固定依赖清单与哈希，`selftest` 对比两次运行 |
| 交付只有日志 | 产物清单、软件画像、安装验证、决策五元组、8 章报告 |

## 🚀 快速开始

| 我想… | 从这里开始 |
|---|---|
| 直接跑通全链路 | [一条命令](#一条命令) |
| 现场演示 / 排障 | [分步执行](#分步执行推荐现场演示) |
| 核对结果 | [实测结果](#-实测结果) |
| 看原始证据 | [`docs/runs/`](docs/runs/) |

**环境要求**：银河麒麟 V10 SP1（x86_64）、Python ≥ 3.8、可用 apt 源、免密 sudo、内存 ≥ 3.8 GB。

> 麒麟上构建 Autotools 项目（如 jq）前，执行 `sudo setstatus softmode`：KYSEC 执行控制会拦截 libtool 的编译子进程，表现为 `KYSEC: 权限不够`。
> 这会临时降低系统执行控制；构建结束请执行 `sudo setstatus enabled` 恢复。

拿到新包先确认版本，避免在 VM 上跑旧代码：

```bash
bash run.sh --version
# adapt-agent 0.4.0
# 构建系统: CMake/Autotools/Meson/Make
# ---- BUILD-INFO ----  commit=... packed_at=...
```

### 一条命令

```bash
bash run.sh all --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --yes \
  --feature-mode full --jobs 2 --install-deb
```

内部顺序：`bootstrap` 门禁 → 依赖分析 → 编译 → 打包 → 安装冒烟 → 画像 → 报告。
`ready=false` 会直接中止，不会带着坏环境继续编译。

### 分步执行（推荐现场演示）

```bash
# 1) 环境准备：审计依赖、生成 env-manifest、装缺失包、检查 swap/头文件/命令
bash run.sh bootstrap \
  --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

# 2) 编译适配：门禁不通过直接拒绝
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap/env-manifest.json
```

## 📦 产物

```text
<out>/report.md                 8 章适配报告
<out>/software-profile.json     软件画像（元数据 / .desktop / 依赖 / 界面）
<out>/verify.json               安装、desktop、ldd 验证
<out>/dist/*.deb                安装包
<out>/decision-log.jsonl        决策五元组（动作/证据/理由/预期/结果）
<out>/bootstrap/env-manifest.json  依赖清单与哈希
```

## 🔧 工作原理

```text
源码 ──▶ Profiler ──▶ 依赖审计 ──▶ bootstrap 门禁 ──▶ Planner ──▶ Builder
                                      │ fail                    │
                                      ▼                         ▼
                                   escalate                  Packager
                                                                │
                           Report ◀── Validator ◀── 安装冒烟 ◀── .deb
```

<div align="center">
  <img src="assets/architecture.png" alt="架构图" width="820">
</div>

- **模型只做判断，不做执行**：Planner / Diagnoser 可接 LLM，所有副作用由确定性执行层完成；
- **没有证据不下结论**：每个动作都落 `decision-log.jsonl`，报告里的数字能指到文件；
- **不会就上报**：低置信、越界、包名不在知识库，一律 `escalate`，不猜（当前 133 条映射，包名在麒麟源逐条验证）。

## 📊 实测结果

目标软件：**KeePassXC 2.7.4** ｜ 平台：麒麟 V10 SP1（x86_64，3.8 GB 内存 + 4 GB swap）

| 指标 | 结果 |
|---|---|
| `bootstrap` | `ready=True`，`failures=[]`，补装 5 个包 |
| `env-manifest` | `38f355ea9fb8b409f527c80ae61b64a113bf610c63079b2f8d44cba40162aa73`（2026-12-14 发布轮） |
| `full` 构建 | `status=ok`，373 个构建目标，117.6 s |
| 软件画像 | 核心 **10/10** + GUI **5/5** |
| 安装验证 | `KeePassXC 2.7.4-snapshot`，`ldd_missing=[]` |
| `.deb` | 4,782,948 B（4.78 MB），Depends 19 项带版本约束 |
| 适配报告 | 8 章 |
| 发布轮 | 五项目 **5/5**，见 `docs/runs/2026-12-14-release/` |
| 单元测试 | 299 项通过、1 项平台用例跳过（共 300 项）；mypy 无问题 |
| 结构门禁 | 重复符号 0、死代码 0；函数 ≤90 行 |

> 上述数字取自 2026-12-14 修复后的发布轮；KeePassXC 的 Depends 19 项、安装与启动均已核验。
> 旧版把画像写成单组满分口径，v0.4 起拆成 core + GUI 两组。

## 🗂 项目结构

```text
.
├─ run.sh                 一键入口（bootstrap / adapt / all / verify）
├─ src/adapt_agent/       工具源码（纯 Python 标准库）
│  ├─ bootstrap.py        环境门禁：依赖、swap、头文件、命令
│  ├─ env_manifest.py     依赖清单与 manifest 哈希
│  ├─ audit_deps.py       源码依赖审计
│  ├─ pipeline.py         编排：分析→计划→构建→打包→验证→报告
│  ├─ software_profile.py 软件画像
│  └─ adapt_report.py     8 章报告
├─ skill/                 智能体 Skill 接口
├─ scripts/               出包、对比、指标脚本
├─ tests/                 单元测试（300 项）
├─ docs/
│  ├─ 复赛/               适配报告、统一镜像自测、答辩PPT、答辩速查、须知、提交清单
│  ├─ 重建/               环境配置指南（含快照/素材）、执行手册（S00–S15 + R00–R10）
│  ├─ 初赛/               初赛归档（4 个 Markdown）
│  ├─ plans/              复赛计划、通用化与决赛、文档整理记录
│  ├─ audits/             项目全面检查
│  └─ runs/               运行证据摘要
├─ assets/                README 图
└─ sources/               目标源码包（不入库）
```

## 📚 文档

> 提交版 PDF/PPTX/ZIP 已在根目录 `基于AI智能体的开源软件编译适配与自动化测试工具-行则无隅-唐明宇-18748812367-复赛材料/`；
> 仓库文档只保留 Markdown。

| 文档 | 内容 |
|---|---|
| [`docs/复赛/适配报告.md`](docs/复赛/适配报告.md) | 8 章适配报告源文档 |
| [`docs/复赛/统一镜像自测.md`](docs/复赛/统一镜像自测.md) | 两次 clean 运行与对比 |
| [`docs/复赛/答辩PPT.md`](docs/复赛/答辩PPT.md) | 9 页答辩提纲、讲稿与问答准备 |
| [`docs/复赛/答辩速查.md`](docs/复赛/答辩速查.md) | 现场口径、评分点映射与讲述顺序 |
| [`docs/复赛/提交清单.md`](docs/复赛/提交清单.md) | 线下提交与现场演示 |
| [`docs/重建/执行手册.md`](docs/重建/执行手册.md) | 从 `10-clean` 重建复赛环境 |
| [`docs/STATUS.md`](docs/STATUS.md) | 当前进度与验收 |

## 🧾 证据

- [`docs/runs/`](docs/runs/)：各轮原始过程证据（`state.json` / `decision-log.jsonl` / `logs/*.log` / `software-profile.json` / `verify.json` / LLM 审计）与摘要；2026-12-14 发布轮的原始文件随仓库和作品包一起交付；

- [`docs/runs/2026-12-09-clean-ab/`](docs/runs/2026-12-09-clean-ab/)：严格 A/B，两次 clean 运行 + `selftest` 0 FAIL；
- [`docs/runs/2026-12-10-rebuild/`](docs/runs/2026-12-10-rebuild/)：`10-clean` 重建后复跑，manifest 哈希与冻结证据一致；
- [`docs/runs/2026-12-08-m2/`](docs/runs/2026-12-08-m2/)：智能体受控场景与 LLM 调用审计（5 次真实调用，原始 `audit/llm-calls.jsonl` 可查）。

## ⚠️ 边界

- `.deb` 不承诺字节级可复现（包内含构建时间）；可复现口径为控制字段、文件清单、大小与画像；
- 软件画像来自静态解析，不启动 GUI 抓运行时控件树；
- 基线 `10-clean` 含工具链与 Qt 依赖，不是裸系统，报告中已注明；
- 复赛为线下答辩；按官方任务书要求仍需提交**完整运行视频（MP4，≤15 分钟）**，现场另备 PPT。

## 🧭 路线：从单软件到通用适配

当前完整验证的是 **KeePassXC 2.7.4（CMake）**。v0.4 正在把构建/依赖/特性处理抽成适配器，
目标覆盖主流 C/C++ 构建系统：

| 构建系统 | 状态 |
|---|---|
| CMake | ✅ 已验证（KeePassXC） |
| Autotools | ✅ 已验证（jq 1.7.1） |
| Meson | ✅ 已验证（libmpdclient 2.20，meson 0.53） |
| Make | ✅ 已验证（lz4 1.9.4） |

发布说明见 [`docs/releases/v0.4.0.md`](docs/releases/v0.4.0.md)。

不在矩阵内的项目，工具不会假装成功：失败阶段会落盘 `escalate.json`，写明卡在哪、日志尾部与首个错误行、下一步建议，并在报告第 8 章引用。
详见 [`docs/plans/通用化与决赛.md`](docs/plans/通用化与决赛.md)。

## 📄 License

[Apache-2.0](LICENSE) © 2026 Adapt Agent Authors

目标软件 KeePassXC 采用 GPL-2.0/3.0；本工具不修改其源码，仅调用其构建系统。
