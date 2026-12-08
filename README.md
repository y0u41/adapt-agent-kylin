# AI 智能体驱动的开源软件编译适配与自动化测试工具

参赛作品（第四届全国先进计算技术创新大赛·专题赛）。
当前阶段：**复赛** —— 目标软件 `KeePassXC 2.7.4`，方向 `任务一：自动编译适配`。

## 现在能做什么

### v0.3（复赛 M1）：一键全链路

```bash
bash run.sh --src /path/to/keepassxc-2.7.4 --out /data/work/adapt --adapt --yes \
  --feature-mode auto --jobs 2
```

链路：源码感知 → 环境探测 → 依赖差异 → 构建计划 → 自动装依赖 → CMake 配置 →
完整编译 → 暂存安装 → `.deb` 打包 → 产物识别 → 软件画像 → 安装/启动验证 → 8 章适配报告。

产物（`<out>/`）：

| 文件 | 内容 |
|---|---|
| `report.md` | 8 章适配报告，数字可追溯 |
| `dist/*.deb` | 安装包（`dpkg-deb` 生成） |
| `software-profile.json` | 元数据、桌面入口、静态 UI 结构、运行时依赖、构建特性 |
| `decision-log.jsonl` | 决策五元组，执行结果已回填 |
| `plan.json` | CMake 参数、装包计划、启用/关闭特性 |
| `logs/` | 配置/编译/安装/打包完整日志 |
| `state.json` | 阶段状态与源码哈希，便于定位失败（断点续跑在 M3） |

### v0.2：分析模式（仍可用）

```bash
python -m adapt_agent.cli analyze --src /path/to/keepassxc-2.7.4 --out artifacts/keepassxc
bash run.sh --src /path/to/keepassxc-2.7.4 --out artifacts/keepassxc --configure
```

产物：`repo-profile.json`、`env-snapshot.json`、`deps-diff.json`、`decision-log.jsonl`、`report.md`。

Windows 上可直接运行（环境探测部分会提示 unsupported），在麒麟内运行即为完整结果。
`unknown` 演示：`python scripts/make_demo_kb.py --drop Minizip --out /tmp/kb.json` 后加 `--kb /tmp/kb.json`。

## 目录

```
src/adapt_agent/
  profiler.py   源码感知（只读、有上限保护）
  prober.py     环境探测（dpkg / pkg-config / 工具链）
  differ.py     差异建模（三类差异 + 可选依赖 + 决策五元组）
  planner.py    构建计划（CMake 参数 / 装包 / 特性开关）
  builder.py    配置 / 编译 / 暂存安装
  packager.py   .deb 打包（dpkg-deb + dpkg-shlibdeps）
  artifacts.py  产物识别（deb / ELF / .desktop / 图标 / 库）
  software_profile.py 软件画像（元数据 / 入口 / 静态 UI / 运行时）
  adapt_report.py     8 章适配报告
  pipeline.py   复赛全链路编排
  reporter.py   分析模式 Markdown 报告
  data/deps-kb.json  依赖映射知识库（可扩展）
run.sh          一键入口（分析 + configure + adapt）
tests/          单元测试（pytest）
docs/           环境指南、复赛 M1/M2 计划、执行卡、决策记录
scripts/        可复现脚本
```

## 文档入口

| 文档 | 内容 |
|---|---|
| `docs/PRD.md` | 产品需求：问题、用户、范围、验收、指标 |
| `docs/Tech_Design.md` | 技术设计：架构、数据模型、错误分类、策略库、安全边界 |
| `docs/AGENTS.md` | 智能体规范：角色、契约、上下文包、护栏、评估 |
| `docs/Build.md` | 构建与运行：本工具 + 目标软件基线协议 |
| `docs/plans/复赛M1.md` | M1 目标、评分映射、差距、里程碑、验收 |
| `docs/plans/复赛M2.md` | M2 LLM/Agent 计划、Tier-1 契约、受控场景、验收门禁 |
| `docs/plans/复赛M3.md` | M3 稳定性、两次 clean 复现、selftest、断点续跑 |
| `skill/SKILL.md` | 可安装的 Agent Skill（多目录适配） |
| `docs/复赛执行卡.md` | VM 上跑通 M1 的操作步骤与排查 |
| `docs/plans/初赛计划.md` | 初赛 14 天排期（历史） |
| `docs/环境配置指南.md` | 麒麟虚拟机与工具链配置 |
| `docs/decisions.md` | 技术决策记录（ADR） |
| `AGENTS.md`（根目录） | 仓库协作宪法（五条原则） |

## 路线

| 版本 | 内容 | 状态 |
|---|---|---|
| v0 | 感知 + 探测 + 差异 + 报告（无 LLM） | 已完成 |
| v0.2 | 一键入口 `run.sh` + 决策五元组 `decision-log.jsonl` + `unknown` 演示 | 已完成 |
| v0.3 | 复赛 M1：编译 → `.deb` → 产物识别 → 软件画像 → 8 章报告 | 代码完成，待 VM 实测 |
| v1 | LLM Planner / Diagnoser + 受控修复循环 + Skill 包 | 未开始 |
| v2 | 两次干净运行 + `selftest.md` + 断点续跑 | 未开始 |
| 复赛 | 软件画像（元数据 / `.desktop` / 界面结构） | 进行中 |
| 决赛 | 用例生成 + GUI 无人值守 + 测试报告 | — |
