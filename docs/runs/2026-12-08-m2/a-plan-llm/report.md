# KeePassXC 复赛适配报告

> 由 `adapt-agent` 自动生成；生成时间 2026-12-08T21:40:36+08:00。

## 1. 执行摘要

本次运行对 `/data/work/baseline/keepassxc-2.7.4` 执行了源码感知、依赖差异分析、依赖处理、CMake 配置、编译、安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。

| 项目 | 结果 |
|---|---|
| 软件 |  |
| 版本 |  |
| 构建结果 |  |
| 安装包 |  |
| 画像完整度 | 0/0（0%） |
| 决策条数 | 4 |
| LLM | deepseek / deepseek-flash（1 次调用） |
| 诊断记录 | 0 |
| 总耗时 | 4.083 s |

## 2. 目标与环境

目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 KeePassXC 2.7.4 完成“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。

| 项 | 值 |
|---|---|
| OS | Kylin V10 SP1 |
| 内核 | 5.4.18-171-generic |
| 架构 | linux |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| 磁盘 | 根 14.0 GB / data 13.4 GB |
| Qt5Core | 5.12.12 |
| 源码 SHA256 |  |

## 3. 源码与构建配置

| 项 | 值 |
|---|---|
| 构建系统 | cmake |
| CMake 最低版本 | 3.3.0 |
| find_package 声明 | 13 |
| CMake 选项 | 16 |
| 关键文件 | CMakeLists.txt、README.md、INSTALL.md |

构建计划（`plan.json`）：

| 项 | 值 |
|---|---|
| 特性模式 | auto |
| 计划来源 | llm |
| LLM 评审 | 采纳 0 项 |
| 生成器 | Ninja |
| 构建类型 | Release |
| CMake 参数 | -G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=OFF -DWITH_XC_DOCS=OFF -DWITH_XC_KEESHARE=ON -DWITH_XC_YUBIKEY=ON |
| 启用特性 | WITH_XC_AUTOTYPE、WITH_XC_KEESHARE、WITH_XC_UPDATECHECK、WITH_XC_X11、WITH_XC_YUBIKEY |
| 关闭特性 | （无） |
| 置信度 | 0.75 |

## 4. 依赖差异与处理

汇总：必需满足 11，缺失 1，版本偏低 0，未知 0，可选 0，阻塞 1。

| 依赖 | 状态 | apt 包 | 证据 |
|---|---|---|---|
| Qt5 | missing | qtbase5-dev、qtbase5-dev-tools、qttools5-dev、qttools5-dev-tools | CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE)) |
| argon2 | ok | libargon2-dev | CMakeLists.txt [library] |
| Botan2 | ok | libbotan-2-dev | CMakeLists.txt [cmake] |
| Minizip | ok | libminizip-dev | src/keeshare/CMakeLists.txt [cmake] (guarded by if(WITH_XC_KEESHARE)) |
| OpenMP | ok | - | CMakeLists.txt [cmake] |
| PCSC | ok | libpcsclite-dev | CMakeLists.txt [cmake] (guarded by if(WITH_XC_YUBIKEY)) |
| PkgConfig | ok | pkg-config | cmake/FindPCSC.cmake [cmake] (guarded by if(NOT WIN32)) |
| QREncode | ok | libqrencode-dev | src/qrcode/CMakeLists.txt [cmake] |
| Qt5X11Extras | ok | libqt5x11extras5-dev | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| Readline | ok | libreadline-dev | cmake/FindReadline.cmake [cmake] |
| X11 | ok | libx11-dev、libxi-dev、libxtst-dev | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| ZLIB | ok | zlib1g-dev | CMakeLists.txt [cmake] |


决策五元组（`decision-log.jsonl`）：

| # | 阶段 | 动作 | 目标 | 预期 | 结果 |
|---|---|---|---|---|---|
| 1 | plan | install_package | qtbase5-dev | 安装 qtbase5-dev 后 Qt5 的检查通过 | skipped |
| 2 | plan | install_package | qtbase5-dev-tools | 安装 qtbase5-dev-tools 后 Qt5 的检查通过 | ok |
| 3 | plan | install_package | qttools5-dev | 安装 qttools5-dev 后 Qt5 的检查通过 | ok |
| 4 | plan | install_package | qttools5-dev-tools | 安装 qttools5-dev-tools 后 Qt5 的检查通过 | ok |


LLM 调用（`audit/llm-calls.jsonl`）：

| 调用 | 阶段 | 模型 | 状态 | 耗时(ms) | 回退 |
|---|---|---|---|---|---|
| llm-0001 | plan | deepseek-flash | ok | 4029 | 否 |

## 5. 编译、安装与打包

| 阶段 | 状态 | 退出码 | 耗时(s) | 日志 |
|---|---|---|---|---|
| preflight | ok |  | 0.001 |  |
| analyze | ok |  | 0.051 |  |
| plan | ok |  | 4.031 |  |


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


画像完整度：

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

- 本次使用的 LLM：deepseek / `deepseek-flash`；调用 1 次，采纳 0 项，回退 False 次；脱敏报告见 `audit/redaction-report.json`。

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
