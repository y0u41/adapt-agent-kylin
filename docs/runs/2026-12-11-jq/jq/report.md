# jq 适配报告

> 由 `adapt-agent` 自动生成；生成时间 2026-12-11T17:06:49+08:00。

## 1. 执行摘要

本次运行对 `/data/work/baseline/jq-1.7.1` 执行了源码感知、依赖差异分析、依赖处理、autotools 配置、编译、安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。

| 项目 | 结果 |
|---|---|
| 软件 | jq |
| 版本 | 1.7.1 |
| 构建结果 | ok |
| 安装包 | /data/work/adapt/jq/dist/jq_1.7.1-1kylin1_amd64.deb |
| 画像完整度 | 6/15（40%） |
| 决策条数 | 0 |
| LLM | 未调用 |
| 诊断记录 | 0 |
| 总耗时 | 32.946 s |

## 2. 目标与环境

目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 jq 1.7.1 完成“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。

| 项 | 值 |
|---|---|
| OS | Kylin V10 SP1 |
| 内核 | 5.4.18-171-generic |
| 架构 | linux |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| 磁盘 | 根 14.1 GB / data 13.5 GB |
| Qt5Core | 5.12.12 |
| 源码 SHA256 | 111d0a9b261f926d9453d30ab8b00c7f132c382c97cee47c3e28850dc3609d79 |

## 3. 源码与构建配置

| 项 | 值 |
|---|---|
| 构建系统 | autotools |
| CMake 最低版本 | 3.1 |
| find_package 声明 | 0 |
| CMake 选项 | 8 |
| 关键文件 | README.md |

构建计划（`plan.json`）：

| 项 | 值 |
|---|---|
| 特性模式 | full |
| 计划来源 | rule |
| LLM 评审 | 未调用 |
| 生成器 | Ninja |
| 构建类型 | Release |
| CMake 参数 | -G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=OFF -DWITH_XC_DOCS=OFF -DWITH_XC_ALL=ON |
| 启用特性 | WITH_XC_AUTOTYPE、WITH_XC_BROWSER、WITH_XC_FDOSECRETS、WITH_XC_KEESHARE、WITH_XC_NETWORKING、WITH_XC_SSHAGENT、WITH_XC_UPDATECHECK、WITH_XC_X11、WITH_XC_YUBIKEY |
| 关闭特性 | （无） |
| 置信度 | 0.9 |

## 4. 依赖差异与处理

汇总：必需满足 0，缺失 0，版本偏低 0，未知 0，可选 0，阻塞 0。

（无）


决策五元组（`decision-log.jsonl`）：

（无）


LLM 调用（`audit/llm-calls.jsonl`）：

（无）

## 5. 编译、安装与打包

| 阶段 | 状态 | 退出码 | 耗时(s) | 日志 |
|---|---|---|---|---|
| preflight | ok |  | 0.032 |  |
| analyze | ok |  | 0.065 |  |
| plan | ok |  | 0.0 |  |
| install | skipped |  |  |  |
| configure | ok | 0 | 6.592 | /data/work/adapt/jq/logs/configure.log |
| build | ok | 0 | 11.036 | /data/work/adapt/jq/logs/build.log |
| install-stage | ok | 0 | 0.372 | /data/work/adapt/jq/logs/install.log |
| package | ok | 0 | 2.938 | /data/work/adapt/jq/logs/package.log |
| artifacts | ok |  | 0.009 |  |
| software-profile | ok |  | 0.388 |  |
| verify | ok |  | 11.514 |  |


`.deb` 信息：

| 字段 | 值 |
|---|---|
| 文件 | /data/work/adapt/jq/dist/jq_1.7.1-1kylin1_amd64.deb |
| SHA256 | 3fb73f8915a28e7bc857f6afe4acb90f696e8480f24153c16677a3c1ea296b30 |
| Package | jq |
| Version | 1.7.1-1kylin1 |
| Architecture | amd64 |
| Depends | libc6 (>= 2.29) |
| Installed-Size | 12503 |
| 文件数 | 13 |

## 6. 产物识别与软件画像

| 产物 | 数量 | 说明 |
|---|---|---|
| 可执行文件 | 1 | ELF，位于 usr/bin 等 |
| .desktop | 0 | 应用菜单入口 |
| 图标 | 0 | hicolor 主题 |
| AppStream | 0 | 元数据 |
| 库 | 6 | 运行时库 |
| 翻译 | 0 | .qm |


软件画像：

| 要素 | 值 |
|---|---|
| 名称 | jq |
| 标识 | jq |
| 版本 | 1.7.1 |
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
| 运行时库 | 4 |
| 缺失库 | 0 |


画像完整度：

| 检查项 | 结果 |
|---|---|
| identity.name | PASS |
| identity.version | PASS |
| identity.summary | MISS |
| identity.license | MISS |
| identity.homepage | MISS |
| desktop.file | MISS |
| desktop.exec | MISS |
| desktop.icon | MISS |
| desktop.categories | MISS |
| binary.main | PASS |
| binary.sha256 | PASS |
| runtime.deps | PASS |
| ui.windows | MISS |
| ui.actions | MISS |
| features | PASS |

## 7. 验证与自测

| 检查 | 结果 | 证据 |
|---|---|---|
| deb 可解析 | PASS | verify.json |
| 安装冒烟 | PASS | /data/work/adapt/jq/logs/install-deb.log |
| 启动版本 | PASS | jq-1.7.1 |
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
