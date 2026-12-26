<h1 align="center"><img src="assets/icon.svg" alt="Adapt Agent" width="64" style="vertical-align: middle;">&nbsp; Adapt Agent</h1>

<p align="center">
  <strong>把开源软件源码，一键变成国产操作系统上可安装的 <code>.deb</code>。</strong><br>
  从依赖审计、环境门禁、编译打包，到软件画像与 8 章适配报告，全链路可复现、可审计。
</p>

<p align="center">
  <a href="#quick-start"><img src="https://img.shields.io/badge/Quick_Start-5_min-blue?style=for-the-badge" alt="Quick Start"></a>
  <a href="#results"><img src="https://img.shields.io/badge/Matrix-5%2F5-brightgreen?style=for-the-badge" alt="Five-project matrix 5/5"></a>
  <a href="#how-it-works"><img src="https://img.shields.io/badge/Build_Systems-4-orange?style=for-the-badge" alt="Four build systems"></a>
  <a href="#results"><img src="https://img.shields.io/badge/Tests-301_passed-brightgreen?style=for-the-badge" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-yellow?style=for-the-badge" alt="License"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/Kylin-V10%20SP1%20%2F%20x86__64-1f6feb" alt="Kylin V10 SP1 x86_64">
  <a href="https://github.com/y0u41/adapt-agent-kylin/actions/workflows/ci.yml"><img src="https://github.com/y0u41/adapt-agent-kylin/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="docs/releases/v0.4.0.md"><img src="https://img.shields.io/badge/version-0.4.0-2ea44f" alt="Version 0.4.0"></a>
  <img src="https://img.shields.io/badge/Report-8%20chapters-blueviolet" alt="8-chapter report">
  <img src="https://img.shields.io/badge/Evidence-raw%20JSON%20%2B%20logs-informational" alt="Raw evidence">
</p>

<p align="center">
  <strong>One Command Line</strong>：面向银河麒麟 V10 SP1（X86）的开源软件自动编译适配工具。<br>
  <a href="#quick-start">快速开始</a> ·
  <a href="#features">核心能力</a> ·
  <a href="#how-it-works">工作原理</a> ·
  <a href="#results">实测结果</a> ·
  <a href="#docs">文档</a> ·
  <a href="#evidence">证据</a> ·
  <a href="docs/复赛/答辩实战指南.md">答辩实战</a>
</p>

<p align="center">
  <img src="assets/hero.svg" alt="Adapt Agent: source → dependency repair → .deb → software profile → 8-chapter report" width="860">
</p>

---

<a id="news"></a>
## 📰 News

- **2026-12-26** 🎬 复赛完整运行视频录制完成并压缩至 **175,104,978 B / 14:22.40 / 1920×1080 / H.264 + AAC**；最终整包通过 6 项 CRC 与证据字段校验。答辩材料更新为 9 页，新增 [答辩实战指南](docs/复赛/答辩实战指南.md)（逐字稿 + 30 题 + 追问链）。
- **2026-12-25** 🧾 负责人终审：恢复 `docs/runs/` 原始过程证据并随作品包交付；适配报告改为「§0 现行发布轮摘要 + 8 章基线正文」；提交校验脚本升级为解析包内证据。
- **2026-12-14** 🛠️ 修复依赖求解的 zlib 遮蔽问题后重跑发布轮：五项目 5/5，KeePassXC 的 Depends 回到 19 项。
- **2026-12-12** 🚀 发布 `v0.4.0`：四种构建系统、五项目矩阵 5/5；完成结构收敛与交付加固。
- **2026-12-11** 🏷️ 仓库公开，固定复赛版本标签 `v0.3.0-semifinal`。
- **2026-12-10** 🔁 从 `02-core-deps` 重拍 `10-clean` 后完整复跑：bootstrap `ready=True`、画像核心 10/10 + GUI 5/5、8 章报告。
- **2026-12-09** 🧪 严格 A/B：两次独立 clean 运行 11 项对比 0 阻断 0 警告（工具版本 0.3）。

<a id="why"></a>
## 💡 为什么需要它

在国产操作系统上编译一个陌生开源项目，通常要经历：缺包 → 猜包名 → 装错 → 再编译 → OOM → 改参数。  
这个过程不可复现、不可审计，换一台机器又要重来。

**Adapt Agent 把这件事变成一条命令，并且每一步都留下证据：**

| 痛点 | 做法 |
|---|---|
| 不知道缺什么依赖 | 从 `CMakeLists.txt`、`pkg_check_modules`、头文件、`thirdparty/` 审计，而不是等报错 |
| 装了包仍编译失败 | `bootstrap` 门禁：包、头文件、命令、swap、源码逐项校验，不通过就拒绝编译 |
| 换台机器结果不同 | `env-manifest` 固定依赖清单与哈希；输入指纹 + `selftest` 对比两次运行 |
| 交付只有日志 | 产物清单、软件画像、安装验证、决策五元组、8 章报告，原始证据随包交付 |
| 大模型不可控 | 模型只做 Planner / Diagnoser 判断；Fixer 校验白名单后执行；越界转 `escalate` |

<a id="features"></a>
## ✨ 核心能力

| 能力 | 它做什么 | 落盘证据 |
|---|---|---|
| 🧬 源码依赖审计 | 扫描 `find_package` / `pkg_check_modules` / `find_library` / 外部 include / `thirdparty/` 五类来源 | `repo-profile.json`、`plan.json`、`env-manifest.json` |
| 🚧 环境门禁 | 校验包、头文件、命令、swap、源码；自动补装缺失包；`ready=False` 直接拒绝编译 | `bootstrap.json`、`env-report.md` |
| 🧱 四构建系统适配 | **CMake/Autotools/Meson/Make** 四个适配器；不支持的输入明确 `escalate` | `buildsystems/`、五项目矩阵 |
| 📦 Debian 打包 | `dpkg-shlibdeps` 反推依赖，处理文件冲突（自动 `Replaces`），出可安装 `.deb` | `dist/*.deb`、`logs/package*.log`、`state.json#deb` |
| 🖼️ 软件画像 | 解析元数据、`.desktop` 功能入口、界面结构、运行时依赖；核心 10 项 + GUI 5 项 | `software-profile.json`、报告第 6 章 |
| 🤖 有边界的智能体 | Planner 评审计划、Diagnoser 分类错误；Fixer 执行白名单动作；Tier-1 脱敏 + 审计 | `audit/llm-calls.jsonl`、`diagnosis/`、`decision-log.jsonl` |
| 🧾 可复现、可审计 | 输入指纹、两轮 A/B 语义对比、决策五元组、原始日志与验证 JSON | `selftest`、`state.json`、`logs/` |
| 🧩 Skill 封装 | `skill/SKILL.md`，可被通用智能体加载调用同一套命令 | `skill-check.md` |

<a id="quick-start"></a>
## 🚀 快速开始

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
`ready=false` 会直接中止，不会带着坏环境继续编译。整条链路无人值守，**0 次交互输入、0 次人工干预**。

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

### 运行后你会得到

```text
<out>/report.md                 8 章适配报告
<out>/software-profile.json     软件画像（元数据 / .desktop / 依赖 / 界面）
<out>/verify.json               安装、desktop、ldd 验证
<out>/dist/*.deb                安装包
<out>/decision-log.jsonl        动作 / 证据 / 理由 / 预期 / 结果
<out>/bootstrap/env-manifest.json  依赖清单与哈希
<out>/logs/*.log                configure / build / package / install 过程日志
```

快速验收一行：

```bash
python3 -c "import json; p='/data/work/adapt/full/'; s=json.load(open(p+'state.json')); v=json.load(open(p+'verify.json')); pr=json.load(open(p+'software-profile.json')); c=pr['completeness_v2']; print(s['status'], v['install_ok'], v['version_output'], v['ldd_missing'], c['core'], c['gui'])"
# ok True KeePassXC 2.7.4-snapshot [] {'passed': 10, 'total': 10} {'applicable': True, 'passed': 5, 'total': 5}
```

<a id="how-it-works"></a>
## 🔧 工作原理

```text
源码 ──▶ Profiler ──▶ 依赖审计 ──▶ bootstrap 门禁 ──▶ Planner ──▶ Builder
                                      │ fail                    │
                                      ▼                         ▼
                                   escalate                  Packager
                                                                │
                          Report ◀── Validator ◀── 安装冒烟 ◀── .deb
```

<p align="center">
  <img src="assets/architecture.png" alt="Adapt Agent 概念架构：感知层 / 决策层 / 执行层 / 证据层" width="760"><br>
  <sub>概念架构（角色职责）。0.4.0 实际实现只有一条编排循环 <code>engine.py</code>；构建执行由 <code>buildsystems/</code> 适配器完成。</sub>
</p>

- **模型只做判断，不做执行**：Planner / Diagnoser 可接 LLM；所有副作用由确定性执行层完成，模型没有 shell。
- **没有证据不下结论**：每个有副作用的动作都落 `decision-log.jsonl` 五元组；报告里的数字能指到 JSON 与日志。
- **不会就上报**：低置信、越界、包名不在知识库，一律 `escalate.json`，不猜。当前 **133 条**依赖映射，包名在麒麟源逐条 `apt-cache` 验证。
- **环境与构建分离**：`bootstrap` 不过，`adapt` 不启动；每轮从 `10-clean` 还原，避免 zlib 等自建包污染系统。

<a id="results"></a>
## 📊 实测结果

**目标软件**：KeePassXC 2.7.4 ｜ **平台**：麒麟 V10 SP1（x86_64，6 核，3.8 GB 内存 + 4 GB swap；发布轮实测 4.6 GB）

| 指标 | 结果 |
|---|---|
| `bootstrap` | `ready=True`，`failures=[]`，自动补装 **5** 个包（含 `qtbase5-private-dev`、`libminizip-dev`、`libusb-1.0-0-dev`） |
| `env-manifest` | 哈希 `38f355ea9fb8b409f527c80ae61b64a113bf610c63079b2f8d44cba40162aa73`（2026-12-14 发布轮） |
| `full` 构建 | `status=ok`，**373** 个构建目标，**117.6 s**（全链路 155.8 s，`-j2`，一次通过） |
| 软件画像 | 核心 **10/10** + GUI **5/5**；59 个界面文件、12 个窗口/对话框、81 个动作、53 个运行时库 |
| 安装验证 | `dpkg -i` 成功；`keepassxc --version` → `KeePassXC 2.7.4-snapshot`；`desktop_ok=true`；`ldd_missing=[]` |
| `.deb` | `keepassxc_2.7.4-1kylin1_amd64.deb`，**4,782,948 B**，58 个文件，Installed-Size 26897，Depends **19 项**带版本约束（`dpkg-shlibdeps`） |
| 发布轮矩阵 | 五项目 **5/5**，全部安装成功，见 `docs/runs/2026-12-14-release/` |
| 独立复跑 | 2026-12-22：`.deb` 4,781,800 B、Depends 19 项、画像核心 10/10 + GUI 5/5、`install_ok=true` |
| 单元测试 | **302 项：301 通过、1 项仅 Linux 跳过**；mypy 无问题；CI 绿（提交版 PDF 定稿于 12-25，口径为 299 通过 + 1 跳过；此后补 2 项诊断回归） |
| 结构门禁 | 重复符号 0、死代码 0；跨模块私有访问 0；外部命令只在 `runner.py`；函数 ≤90 行 |

### 五项目矩阵（2026-12-14 发布轮）

| 项目 | 构建系统 | 类型 | `.deb` | 软件画像 |
|---|---|---|---|---|
| KeePassXC 2.7.4 | CMake | GUI | 4,782,948 B | 核心 10/10 + GUI 5/5 |
| jq 1.7.1 | Autotools | CLI | 1,919,112 B | 核心 8/9（仅缺 vendor） |
| libmpdclient 2.20 | Meson | 库 | 119,912 B | 核心 8/9（仅缺 vendor） |
| lz4 1.9.4 | Make | CLI + 库 | 166,960 B | 核心 8/9（仅缺 vendor） |
| zlib 1.3.1 | CMake | 库 | 97,648 B | 核心 8/9（仅缺 vendor，自动 `Replaces: zlib1g-dev`） |

> 上述数字取自 2026-12-14 修复后的发布轮；KeePassXC 的 Depends 19 项、安装与启动均已核验。
> 旧版把画像写成单组满分口径；v0.4 起拆成 core + GUI 两组。

<a id="roadmap"></a>
## 🧭 路线：从单软件到通用适配

当前完整验证的是 **KeePassXC 2.7.4（CMake）**。v0.4.0 已把构建、依赖与特性处理抽成适配器和知识库，覆盖主流 C/C++ 构建系统：

| 构建系统 | 状态 |
|---|---|
| CMake | ✅ 已验证（KeePassXC 2.7.4、zlib 1.3.1） |
| Autotools | ✅ 已验证（jq 1.7.1） |
| Meson | ✅ 已验证（libmpdclient 2.20，meson 0.53） |
| Make | ✅ 已验证（lz4 1.9.4） |

不在矩阵内的项目，工具不会假装成功：失败阶段会落盘 `escalate.json`，写明卡在哪、日志尾部与首个错误行、下一步建议，并在报告第 8 章引用。
详见 [`docs/plans/通用化与决赛.md`](docs/plans/通用化与决赛.md) 与 [`docs/releases/v0.4.0.md`](docs/releases/v0.4.0.md)。

<a id="structure"></a>
## 🗂 项目结构

```text
.
├─ run.sh                  一键入口（bootstrap / adapt / all / verify）
├─ src/adapt_agent/        工具源码（纯 Python 标准库）
│  ├─ bootstrap.py         环境门禁：依赖、swap、头文件、命令
│  ├─ env_manifest.py      依赖清单与 manifest 哈希
│  ├─ audit_deps.py        源码依赖审计
│  ├─ pipeline.py          编排：分析→计划→构建→打包→验证→报告
│  ├─ engine.py            唯一编排循环
│  ├─ software_profile.py  软件画像
│  └─ adapt_report.py      8 章报告
├─ src/adapt_agent/buildsystems/   CMake / Autotools / Meson / Make 适配器
├─ src/adapt_agent/resolver/       包名求解与确定性修复
├─ src/adapt_agent/validator/      安装、desktop、ldd 验证
├─ skill/                  智能体 Skill 接口（SKILL.md + references）
├─ scripts/                出包、对比、指标、提交校验脚本
├─ tests/                  单元测试（302 项）
├─ docs/
│  ├─ 复赛/                适配报告、统一镜像自测、答辩材料、视频脚本、答辩实战指南
│  ├─ 重建/                环境配置指南、执行手册（S00–S15 + R00–R10）
│  ├─ 初赛/                初赛归档（4 个 Markdown）
│  ├─ plans/               复赛计划、通用化与决赛、文档整理记录
│  ├─ audits/              项目全面检查
│  └─ runs/                各轮运行证据（原始 JSON / JSONL / 日志）
├─ assets/                 README 图与答辩模板
└─ sources/                目标源码包（不入库）
```

<a id="docs"></a>
## 📚 文档

> 复赛提交版 PDF/PPTX/ZIP 位于根目录 `...-复赛材料/`（本地交付，不随仓库分发）；仓库文档保留 Markdown 源。

| 文档 | 内容 |
|---|---|
| [`docs/复赛/适配报告.md`](docs/复赛/适配报告.md) | 23 页适配报告源文档：§0 现行发布轮 + 8 章 + 附录 A–G |
| [`docs/复赛/统一镜像自测.md`](docs/复赛/统一镜像自测.md) | 两次 clean 运行、11 项一致性与通用化自测 |
| [`docs/复赛/答辩实战指南.md`](docs/复赛/答辩实战指南.md) | 9 页逐字稿、五组日期口径、30 道评委题、追问链 |
| [`docs/复赛/答辩PPT.md`](docs/复赛/答辩PPT.md) | 9 页答辩提纲、讲稿与问答准备 |
| [`docs/复赛/答辩速查.md`](docs/复赛/答辩速查.md) | 现场口径、评分点映射与讲述顺序 |
| [`docs/复赛/提交清单.md`](docs/复赛/提交清单.md) | 线下提交与现场演示 |
| [`docs/重建/执行手册.md`](docs/重建/执行手册.md) | 从 `10-clean` 重建复赛环境 |
| [`docs/STATUS.md`](docs/STATUS.md) | 当前进度与验收 |
| [`docs/decisions.md`](docs/decisions.md) | ADR-0001 至 ADR-0021：关键取舍与证据 |

<a id="evidence"></a>
## 🧾 证据

- [`docs/runs/`](docs/runs/)：各轮原始过程证据（`state.json`、`decision-log.jsonl`、`logs/*.log`、`software-profile.json`、`verify.json`、LLM 审计）与摘要；2026-12-14 发布轮原始文件随仓库和作品包一起交付；
- [`docs/runs/2026-12-09-clean-ab/`](docs/runs/2026-12-09-clean-ab/)：严格 A/B，两次独立 clean 运行 + `selftest` 0 阻断 0 警告；
- [`docs/runs/2026-12-10-rebuild/`](docs/runs/2026-12-10-rebuild/)：`10-clean` 重拍后复跑；
- [`docs/runs/2026-12-08-m2/`](docs/runs/2026-12-08-m2/)：智能体受控场景 A/B/C 与 LLM 调用审计（5 次真实调用，原始 `audit/llm-calls.jsonl` 可查）；
- [`docs/runs/2026-12-12-escalate/`](docs/runs/2026-12-12-escalate/)：两次真实失败均产出证据化 `escalate.json`；
- [`docs/runs/2026-12-14-release/`](docs/runs/2026-12-14-release/)：修复后发布轮，五项目 5/5，KeePassXC Depends 19 项。

<a id="boundaries"></a>
## ⚠️ 边界与已知限制

- `.deb` **不承诺字节级可复现**（包内含构建时间、压缩差异）；可复现口径为控制字段、文件清单、大小、画像与验证结论语义一致；
- 软件画像的界面结构来自**静态解析**（`.ui` / 源码 / `.desktop` / AppStream），不启动 GUI 抓运行时控件树；
- 基线 `10-clean` 含工具链与 Qt/Botan 等开发库，**不是裸系统**，报告中已列明；工具仍自动补装 5 个缺失包；
- 发布轮为保证可复现默认 `ADAPT_LLM=off`、0 次模型调用；真实调用证据在 12-08 受控场景与 12-26 视频补录（共 5 + 2 次，两组成绩分开统计）；
- OOM 自动降并发有单元测试覆盖，**真机未触发过 OOM**；
- 官方“正确安装包”与“软件画像标准要素清单”未随当前资料提供，因此不宣称与官方包逐字段一致；
- 支持范围：C/C++ + CMake/Autotools/Meson/Make + `.deb`；不承诺 Rust/Go/Node、RPM/AppImage/Flatpak。

<a id="contributing"></a>
## 🤝 参与贡献

欢迎提交 issue 和 PR。改动请保持“**小步、可验证、有证据**”：

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m pytest -q
python scripts/check_all.py
```

更多约定见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

<a id="security"></a>
## 🔐 安全

- 模型默认关闭；打开后只外发 Tier-1 结构化字段与脱敏错误片段，不传源码、完整日志或密钥；
- API key 只从环境变量或本地配置读取，不入库、不进作品包、不进画面；
- 所有模型调用写 `audit/llm-calls.jsonl`，`scripts/check_llm_audit.py` 做敏感内容扫描；
- 外部命令统一经 `runner.py`，副作用由白名单 Fixer 执行，越界转 `escalate.json`。

详见 [`SECURITY.md`](SECURITY.md)。

<a id="citation"></a>
## 📖 引用

如果本项目对你的研究或工程有帮助，请引用：

```bibtex
@software{adapt_agent_kylin,
  title  = {Adapt Agent: Automated Source Compilation and Adaptation for Kylin},
  author = {Adapt Agent Authors},
  year   = {2026},
  url    = {https://github.com/y0u41/adapt-agent-kylin},
  license = {Apache-2.0}
}
```

元数据见 [`CITATION.cff`](CITATION.cff)。

<a id="license"></a>
## 📄 License

[Apache-2.0](LICENSE) © 2026 Adapt Agent Authors

目标软件 KeePassXC 采用 GPL-2.0/3.0；本工具不修改其源码，仅调用其构建系统。提交包只包含本工具源码与运行证据，不随仓库分发目标软件的源码或二进制。
