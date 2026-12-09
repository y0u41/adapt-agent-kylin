# AI 智能体驱动的开源软件编译适配与自动化测试工具

> 第四届全国先进计算技术创新大赛 · 专题赛 · 任务一（自动编译适配）
> 目标软件：**KeePassXC 2.7.4**
> 环境：银河麒麟桌面操作系统 V10 SP1（X86）

一条命令，把开源软件源码变成可安装的 `.deb`，并自动产出产物清单、软件画像、安装验证与 8 章适配报告；
同一份输入从干净快照跑两次，结果可逐项对比。

## 1. 交付物

| 交付物 | 位置 |
|---|---|
| 工具与源码 | 本仓库（`run.sh`、`src/adapt_agent/`、`skill/`） |
| 一键说明 | 本文件 |
| 适配报告（8 章） | `docs/复赛/适配报告.pdf`（可编辑版 `.docx` 同目录） |
| 统一镜像自测结果 | `docs/复赛/统一镜像自测.pdf` |
| 视频脚本 | `docs/复赛/复赛视频脚本.pdf` |
| 答辩材料 | `docs/复赛/答辩.pdf`（10 页，讲稿在备注） |
| 运行证据 | `docs/runs/2026-12-09-clean-ab/`（两次 clean 运行 + 对比） |
| 智能体证据 | `docs/runs/2026-12-08-m2/`（受控场景 + 调用审计） |

## 2. 环境要求

- 麒麟 V10 SP1（X86），内存 ≥ 3.8 GB，磁盘 ≥ 10 GB；
- 可用的 apt 源（环境准备阶段需要安装依赖）；
- 免密 sudo（或运行过程中手动输入一次密码）；
- Python ≥ 3.8，`python3` 可用。

## 3. 快速开始

### 3.1 一条命令（推荐）

```bash
bash run.sh all --src /path/to/keepassxc-2.7.4 \
  --out /data/work/adapt/full --yes \
  --feature-mode full --jobs 2 --install-deb
```

内部顺序：先跑 `bootstrap`（默认 `full` 清单），`ready=false` 直接中止；通过后自动带
`<out>/bootstrap/env-manifest.json` 进入 `adapt`。产物在 `<out>/`，门禁结论在 `<out>/bootstrap/`。

### 3.2 环境准备（分步，门禁）

```bash
bash run.sh bootstrap \
  --src /path/to/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap \
  --profile full
```

判据：

```bash
python3 -c "import json;d=json.load(open('/data/work/adapt/bootstrap/bootstrap.json'));print(d['ready'],d['failures'])"
# True []
```

`bootstrap` 会检查系统与 swap、从源码审计依赖、生成 `env-manifest.json`、安装缺失的 apt 包，
并逐项校验包、头文件、命令与源码。**不通过时 `adapt` 会拒绝启动**。

### 3.3 编译适配（分步，全链路）

```bash
bash run.sh --src /path/to/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap/env-manifest.json
```

默认 `--feature-mode auto`；`full` 保留全部可选特性。`--yes` 表示全程无人值守。

### 3.4 两次运行对比

```bash
python3 scripts/selftest.py --a <第一轮输出> --b <第二轮输出> --out <对比目录>
cat <对比目录>/selftest.md
```

## 4. 产物

| 文件 | 内容 |
|---|---|
| `dist/*.deb` | 可安装的 Debian 包（`DESTDIR` + `dpkg-shlibdeps` + `dpkg-deb`） |
| `software-profile.json` | 软件画像：元数据、`.desktop`、图标、MIME、翻译、运行时依赖、静态 UI 结构 |
| `artifacts.json` | 产物识别与分类 |
| `verify.json` | 安装冒烟、版本输出、`.desktop` 校验、依赖闭包 |
| `report.md` | 8 章适配报告，数字可追溯 |
| `decision-log.jsonl` | 决策五元组：动作、证据、理由、预期、结果 |
| `plan.json` | CMake 参数、装包计划、启用/关闭特性 |
| `state.json` | 阶段状态、输入指纹、耗时、`.deb` 信息 |
| `logs/` | 配置 / 编译 / 安装 / 打包日志 |
| `audit/` | LLM 调用审计与脱敏统计 |

## 5. 工作原理

```text
bootstrap：系统检查 → 源码依赖审计 → env-manifest → 装包 → 包/头文件/命令校验 → 门禁
adapt：preflight → analyze → plan → install → configure → build → install-stage
      → package → artifacts → software-profile → verify → report
```

设计要点：

1. **环境与构建分离**：环境问题在编译前暴露，不进入构建阶段；
2. **依赖来自源码**：`find_package`、`pkg_check_modules`、`find_library`、外部头文件、`thirdparty`；
   能识别 `qtbase5-private-dev`、`libusb-1.0-0-dev` 这类隐藏依赖；
3. **模型只判断不执行**：Planner / Diagnoser 输出结构化 JSON，Fixer 只执行白名单动作并校验包名；
4. **可复现**：输入指纹（源码、工具版本、环境清单、参数、模型开关）一致才允许续跑与对比；
5. **证据落盘**：每个动作写决策五元组，每个数字可回溯到 JSON 或日志。

## 6. 目录

```text
run.sh                 一键入口（bootstrap / verify-env / adapt / verify）
src/adapt_agent/       工具实现
  bootstrap.py         环境准备与门禁
  env_manifest.py      依赖清单生成与校验
  audit_deps.py        源码依赖审计
  planner.py           规则计划 + LLM 评审
  diagnoser.py         错误诊断（E1–E8）
  fixer.py             动作翻译与白名单执行
  pipeline.py          全链路编排、输入指纹、断点续跑
  software_profile.py  软件画像
  adapt_report.py      8 章报告
skill/SKILL.md         可安装的 Agent Skill
scripts/               可复现脚本（selftest、受控场景、打包、文档生成）
tests/                 单元测试
docs/                  方案、计划、报告、运行证据
```

## 7. 已验证结果

| 项 | 结果 |
|---|---|
| 构建 | 373 个目标，125.1 s（3.8 GB 内存，`-j2`） |
| 产物 | `keepassxc_2.7.4-1kylin1_amd64.deb`，4.78 MB |
| 安装与启动 | `dpkg -i` 成功，`KeePassXC 2.7.4-snapshot` |
| 依赖闭包 | `ldd_missing=[]` |
| 软件画像 | 15 / 15 |
| 两次 clean 运行 | 11 项检查 0 阻断 0 警告 |
| 智能体 | 受控场景 A/B/C 通过，审计合规，离线回归 0 次调用 |

## 8. 质量门禁

提交前会跑这几条，任何一条不通过都不打包：

```bash
py scripts/check_all.py       # 一条命令跑完下列五项
```

等价于：

```bash
py -m pytest
py scripts/check_py38.py      # 目标环境 Python 3.8
py scripts/check_docs.py      # 文档路径与关键数字
py scripts/scan_repo.py       # 密钥与主机绝对路径
py scripts/make_submit_bundle.py --dry-run
```

当前结果：

```text
161 passed, 1 skipped（覆盖率 70%）
86 个文件，0 个问题
文档检查通过
367 个文件，命中 0 处（含 .docx/.pptx 内部 XML）
201 个文件，3.97 MB
```

## 8. 边界

- `.deb` 不承诺字节级可复现（包内含构建时间），可复现口径为控制字段、文件清单、大小与画像；
- 软件画像的界面结构来自静态解析，不启动 GUI 抓运行时控件树；
- 干净基线 `10-clean` 含部分开发工具链，不是裸系统，报告中已列明；
- OOM 自动降并发由单元测试覆盖，未在真机触发。

## 9. 文档

先看 `docs/README.md`（现行/历史文档索引）。

| 文档 | 内容 |
|---|---|
| `docs/复赛/适配报告.pdf` | 8 章适配报告（提交版） |
| `docs/复赛/统一镜像自测.pdf` | 两次 clean 运行与对比 |
| `docs/复赛/复赛视频脚本.pdf` | 视频分镜与旁白 |
| `docs/复赛/录制执行卡.pdf` | 录制前检查、掐表与故障速查 |
| `docs/复赛/录制前30分钟清单.pdf` | 换 key + 环境复位 + OBS 检查 |
| `docs/PRD.md` | 产品需求与验收 |
| `docs/Tech_Design.md` | 技术设计 |
| `docs/AGENTS.md` | 智能体规范 |
| `docs/decisions.md` | 技术决策记录 |
| `docs/复赛执行卡.md` | VM 操作与排查 |
| `AGENTS.md` | 仓库协作约定 |
