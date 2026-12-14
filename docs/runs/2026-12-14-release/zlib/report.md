# zlib 适配报告

> 由 `adapt-agent` 自动生成；生成时间 2026-12-14T11:43:03+08:00。

## 1. 执行摘要

本次运行对 `/data/work/baseline/zlib-1.3.1` 执行了源码感知、依赖差异分析、依赖处理、cmake 配置、编译、安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。

| 项目 | 结果 |
|---|---|
| 软件 | zlib |
| 版本 | 1.3.1 |
| 构建结果 | ok |
| 安装包 | /data/work/adapt/release/zlib/dist/zlib_1.3.1-1kylin1_amd64.deb |
| 画像完整度 | 核心 8/9，GUI 不适用 |
| 决策条数 | 3 |
| 交互方式 | 无 stdin 交互（工具源码静态检查，见 tests/test_no_prompts.py） |
| LLM | 未调用 |
| 诊断记录 | 0 |
| 总耗时 | 6.209 s |

## 2. 目标与环境

目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 zlib 1.3.1 完成“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。

| 项 | 值 |
|---|---|
| OS | Kylin V10 SP1 |
| 内核 | 5.4.18-171-generic |
| 架构 | x86_64 |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| 磁盘 | 根 13.8 GB / data 13.4 GB |
| 源码 SHA256 | fe04749ec2be30b7a55bd585204908cc4f375be850819d0efb236b1d83c37616 |

## 3. 源码与构建配置

| 项 | 值 |
|---|---|
| 构建系统 | cmake |
| 关键文件 | CMakeLists.txt |
| CMake 最低版本 | 2.4.4...3.15.0 |
| find_package 声明 | 0 |
| CMake 选项 | 1 |

构建计划（`plan.json`）：

| 项 | 值 |
|---|---|
| 特性模式 | full |
| 计划来源 | rule |
| LLM 评审 | 未调用 |
| 生成器 | Ninja |
| 构建类型 | Release |
| CMake 参数 | -G Ninja -DCMAKE_BUILD_TYPE=Release |
| 启用特性 | （默认） |
| 关闭特性 | （无） |
| 置信度 | 0.9 |

## 4. 依赖差异与处理

汇总：必需满足 0，缺失 0，版本偏低 0，未知 0，可选 0，阻塞 0。

（无）


决策五元组（`decision-log.jsonl`）：

| # | 阶段 | 动作 | 目标 | 预期 | 结果 |
|---|---|---|---|---|---|
| 1 | bootstrap | skip_install | apt | 无需改动系统，直接进入构建 | skipped |
| 2 | package | declare_replaces | zlib | 在 control 中声明 Replaces，使 dpkg -i 可以替换这些文件 | ok |
| 3 | verify | install_deb | zlib_1.3.1-1kylin1_amd64.deb | dpkg -i 返回 0 | ok |


LLM 调用（`audit/llm-calls.jsonl`）：

（无）

## 5. 编译、安装与打包

| 阶段 | 状态 | 退出码 | 耗时(s) | 日志 |
|---|---|---|---|---|
| preflight | ok |  | 0.035 |  |
| analyze | ok |  | 0.05 |  |
| plan | ok |  | 0.0 |  |
| install | skipped |  |  |  |
| configure | ok | 0 | 0.268 | /data/work/adapt/release/zlib/logs/configure.log |
| build | ok | 0 | 1.48 | /data/work/adapt/release/zlib/logs/build.log |
| install-stage | ok | 0 | 0.01 | /data/work/adapt/release/zlib/logs/install.log |
| package | ok | 0 | 0.712 | /data/work/adapt/release/zlib/logs/package.log |
| artifacts | ok |  | 0.001 |  |
| software-profile | ok |  | 0.204 |  |
| verify | ok |  | 3.449 |  |


`.deb` 信息：

| 字段 | 值 |
|---|---|
| 文件 | /data/work/adapt/release/zlib/dist/zlib_1.3.1-1kylin1_amd64.deb |
| SHA256 | 2c1c746aec8ebe41ad3abaca241edbb1e01e393f29848fc3e288c1756680bed9 |
| Package | zlib |
| Version | 1.3.1-1kylin1 |
| Architecture | amd64 |
| Depends | libc6 |
| 依赖求解 | none |
| Installed-Size | 387 |
| 文件数 | 4 |

## 6. 产物识别与软件画像

| 产物 | 数量 | 说明 |
|---|---|---|
| 可执行文件 | 0 | ELF，位于 usr/bin 等 |
| .desktop | 0 | 应用菜单入口 |
| 图标 | 0 | hicolor 主题 |
| AppStream | 0 | 元数据 |
| 库 | 3 | 运行时库 |
| 翻译 | 0 | .qm |


软件画像：

| 要素 | 值 |
|---|---|
| 名称 | zlib |
| 标识 | zlib |
| 版本 | 1.3.1 |
| 厂商 |  |
| 许可证 | Zlib |
| 主页 | http://zlib.net/ |
| 分类 |  |
| 桌面入口 |  |
| 图标 |  |
| 界面文件 | 0 |
| 窗口/对话框 | 0 |
| 动作 | 0 |
| 主窗口菜单 | 0 |
| 运行时库 | 2 |
| 缺失库 | 0 |


画像完整度（core + GUI）：

| 检查项 | 结果 |
|---|---|
| core.name | PASS |
| core.id | PASS |
| core.version | PASS |
| core.vendor | MISS |
| core.license | PASS |
| core.homepage | PASS |
| core.binary | PASS |
| core.runtime_deps | PASS |
| core.installed_size | PASS |
| core.desktop | N/A |
| gui.icon | N/A |
| gui.categories | N/A |
| gui.appdata | N/A |
| gui.interface | N/A |
| gui.startup | N/A |

## 7. 验证与自测

| 检查 | 结果 | 证据 |
|---|---|---|
| deb 可解析 | PASS | verify.json |
| 安装冒烟 | PASS | /data/work/adapt/release/zlib/logs/install-deb.log |
| 启动版本 | SKIP |  |
| desktop 校验 | SKIP |  |
| LLM 诊断 | 未触发 | diagnosis/ |
| ldd 缺失库 | PASS |  |

## 8. 限制、合规与复现

- 软件画像的界面结构来自 `.ui` 与源码静态解析，未启动 GUI 抓运行时控件树；报告已标注 `ui.source=static`。

- `.deb` 由暂存树 + `dpkg-deb` 生成，未做签名与仓库发布；依赖字段由 `dpkg-shlibdeps` 或 `ldd` 回退生成。

- 构建资源受限（3.8 GB 内存 + swap），默认 `-j2`，OOM 时自动降 `-j1` 并重试。

- LLM 若启用，只发送 Tier-1 结构化字段，不发送源码与原始日志；调用审计见 `audit/llm-calls.jsonl`。

- 复现命令：`bash run.sh --src <源码> --out <产物目录> --adapt --yes`。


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
