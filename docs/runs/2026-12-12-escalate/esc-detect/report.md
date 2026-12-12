# unsupported-demo 适配报告

> 由 `adapt-agent` 自动生成；生成时间 2026-12-12T12:23:01+08:00。

## 1. 执行摘要

本次运行对 `/data/work/baseline/unsupported-demo` 执行了源码感知、依赖差异分析、依赖处理、构建系统 配置、编译、安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。

| 项目 | 结果 |
|---|---|
| 软件 |  |
| 版本 |  |
| 构建结果 |  |
| 安装包 |  |
| 画像完整度 | 未生成 |
| 决策条数 | 0 |
| LLM | 未调用 |
| 诊断记录 | 0 |
| 总耗时 | 0 s |

## 2. 目标与环境

目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 unsupported-demo  完成“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。

| 项 | 值 |
|---|---|
| OS |  |
| 内核 |  |
| 架构 |  |
| CPU |  |
| 内存 | 3.8 GB GB |
| 磁盘 |  |
| Qt5Core |  |
| 源码 SHA256 | a0ccf202a0e62f94d3d0331d0ca5305495512e3c10690b996ec08a65b2a65bd6 |

## 3. 源码与构建配置

| 项 | 值 |
|---|---|
| 构建系统 |  |
| CMake 最低版本 |  |
| find_package 声明 | 0 |
| CMake 选项 | 0 |
| 关键文件 |  |

构建计划（`plan.json`）：

| 项 | 值 |
|---|---|
| 特性模式 |  |
| 计划来源 | rule |
| LLM 评审 | 未调用 |
| 生成器 |  |
| 构建类型 |  |
| CMake 参数 |  |
| 启用特性 | （默认） |
| 关闭特性 | （无） |
| 置信度 |  |

## 4. 依赖差异与处理

汇总：必需满足 0，缺失 0，版本偏低 0，未知 0，可选 0，阻塞 0。

（无）


决策五元组（`decision-log.jsonl`）：

（无）


LLM 调用（`audit/llm-calls.jsonl`）：

（无）

## 5. 编译、安装与打包

（无）


`.deb` 信息：

| 字段 | 值 |
|---|---|
| 文件 |  |
| SHA256 |  |
| Package |  |
| Version |  |
| Architecture |  |
| Depends |  |
| Installed-Size |  |
| 文件数 |  |

## 6. 产物识别与软件画像

| 产物 | 数量 | 说明 |
|---|---|---|
| 可执行文件 | 0 | ELF，位于 usr/bin 等 |
| .desktop | 0 | 应用菜单入口 |
| 图标 | 0 | hicolor 主题 |
| AppStream | 0 | 元数据 |
| 库 | 0 | 运行时库 |
| 翻译 | 0 | .qm |


软件画像：

| 要素 | 值 |
|---|---|
| 名称 |  |
| 标识 |  |
| 版本 |  |
| 厂商 |  |
| 许可证 |  |
| 主页 |  |
| 分类 |  |
| 桌面入口 |  |
| 图标 |  |
| 界面文件 | 0 |
| 窗口/对话框 | 0 |
| 动作 | 0 |
| 主窗口菜单 | 0 |
| 运行时库 | 0 |
| 缺失库 | 0 |


画像完整度（15 项）：

（无）

## 7. 验证与自测

| 检查 | 结果 | 证据 |
|---|---|---|
| deb 可解析 | FAIL | verify.json |
| 安装冒烟 | FAIL |  |
| 启动版本 | SKIP |  |
| desktop 校验 | FAIL |  |
| LLM 诊断 | 未触发 | diagnosis/ |
| ldd 缺失库 | PASS |  |

## 8. 限制、合规与复现

- 软件画像的界面结构来自 `.ui` 与源码静态解析，未启动 GUI 抓运行时控件树；报告已标注 `ui.source=static`。

- `.deb` 由暂存树 + `dpkg-deb` 生成，未做签名与仓库发布；依赖字段由 `dpkg-shlibdeps` 或 `ldd` 回退生成。

- 构建资源受限（3.8 GB 内存 + swap），默认 `-j2`，OOM 时自动降 `-j1` 并重试。

- LLM 若启用，只发送 Tier-1 结构化字段，不发送源码与原始日志；调用审计见 `audit/llm-calls.jsonl`。

- 复现命令：`bash run.sh --src <源码> --out <产物目录> --adapt --yes`。


### 失败交接（escalate）

- 阶段：`preflight`；原因分类：`unsupported_build_system`；摘要：RuntimeError: 源码目录缺少受支持的构建系统（当前支持 CMake/Autotools/Meson/Make）: /data/work/baseline/unsupported-demo

- 下一步：确认构建系统在支持矩阵内（CMake/Autotools/Meson/Make），否则属于范围外；确认源码目录完整、构建文件存在（CMakeLists.txt / configure / meson.build / Makefile）；先跑 bootstrap，确认 ready=true 再进入 adapt

- 详情见 `escalate.json`（含日志尾部与首个错误行）。


### 证据索引

| 文件 | 用途 |
|---|---|
| repo-profile.json | 源码感知 |
| env-snapshot.json | 环境指纹 |
| deps-diff.json | 依赖差异 |
| plan.json | 构建计划 |
| decision-log.jsonl | 决策五元组 |
| audit/llm-calls.jsonl | LLM 调用审计 |
| audit/redaction-report.json | 脱敏规则命中统计 |
| diagnosis/ | 失败诊断 JSON |
| logs/ | 配置/编译/安装/打包日志 |
| artifacts.json | 产物识别 |
| software-profile.json | 软件画像 |
| verify.json | 安装与启动验证 |
| metrics.json | 耗时与资源指标 |
