# KeePassXC 复赛适配报告

> 由 `adapt-agent` 自动生成；生成时间 2026-12-08T21:43:56+08:00。

## 1. 执行摘要

本次运行对 `/data/work/baseline/keepassxc-2.7.4` 执行了源码感知、依赖差异分析、依赖处理、CMake 配置、编译、安装到暂存目录、`.deb` 打包、产物识别、软件画像与安装冒烟验证。

| 项目 | 结果 |
|---|---|
| 软件 | KeePassXC |
| 版本 | 2.7.4 |
| 构建结果 | ok |
| 安装包 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/dist/keepassxc_2.7.4-1kylin1_amd64.deb |
| 画像完整度 | 15/15（100%） |
| 决策条数 | 11 |
| LLM | deepseek / deepseek-flash（1 次调用） |
| 诊断记录 | 1 |
| 总耗时 | 199.208 s |

## 2. 目标与环境

目标：在银河麒麟桌面操作系统 V10 SP1（X86）上，对 KeePassXC 2.7.4 完成“源码输入 → 编译修复 → 安装包与桌面快捷方式识别 → 软件画像输出”的自动化。

| 项 | 值 |
|---|---|
| OS | Kylin V10 SP1 |
| 内核 | 5.4.18-171-generic |
| 架构 | linux |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| 磁盘 | 根 13.9 GB / data 13.5 GB |
| Qt5Core | 5.12.12 |
| 源码 SHA256 | 16a8719f7652b6f11188298697a3e699b5851a3a83bf07c8ede0f06e201782ee |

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
| 特性模式 | full |
| 计划来源 | llm |
| LLM 评审 | 采纳 9 项 |
| 生成器 | Ninja |
| 构建类型 | Release |
| CMake 参数 | -G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=OFF -DWITH_XC_DOCS=OFF -DWITH_XC_ALL=ON -DWITH_XC_AUTOTYPE=ON -DWITH_XC_BROWSER=ON -DWITH_XC_FDOSECRETS=ON -DWITH_XC_KEESHARE=ON -DWITH_XC_NETWORKING=ON -DWITH_XC_SSHAGENT=ON -DWITH_XC_UPDATECHECK=ON -DWITH_XC_YUBIKEY=ON |
| 启用特性 | WITH_XC_AUTOTYPE、WITH_XC_BROWSER、WITH_XC_FDOSECRETS、WITH_XC_KEESHARE、WITH_XC_NETWORKING、WITH_XC_SSHAGENT、WITH_XC_UPDATECHECK、WITH_XC_X11、WITH_XC_YUBIKEY |
| 关闭特性 | （无） |
| 置信度 | 0.82 |

## 4. 依赖差异与处理

汇总：必需满足 11，缺失 1，版本偏低 0，未知 0，可选 0，阻塞 1。

| 依赖 | 状态 | apt 包 | 证据 |
|---|---|---|---|
| Minizip | missing | libminizip-dev | src/keeshare/CMakeLists.txt [cmake] (guarded by if(WITH_XC_KEESHARE)) |
| argon2 | ok | libargon2-dev | CMakeLists.txt [library] |
| Botan2 | ok | libbotan-2-dev | CMakeLists.txt [cmake] |
| OpenMP | ok | - | CMakeLists.txt [cmake] |
| PCSC | ok | libpcsclite-dev | CMakeLists.txt [cmake] (guarded by if(WITH_XC_YUBIKEY)) |
| PkgConfig | ok | pkg-config | cmake/FindPCSC.cmake [cmake] (guarded by if(NOT WIN32)) |
| QREncode | ok | libqrencode-dev | src/qrcode/CMakeLists.txt [cmake] |
| Qt5 | ok | qtbase5-dev、qtbase5-dev-tools、qttools5-dev、qttools5-dev-tools | CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE)) |
| Qt5X11Extras | ok | libqt5x11extras5-dev | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| Readline | ok | libreadline-dev | cmake/FindReadline.cmake [cmake] |
| X11 | ok | libx11-dev、libxi-dev、libxtst-dev | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| ZLIB | ok | zlib1g-dev | CMakeLists.txt [cmake] |


决策五元组（`decision-log.jsonl`）：

| # | 阶段 | 动作 | 目标 | 预期 | 结果 |
|---|---|---|---|---|---|
| 1 | plan | install_package | libminizip-dev | 安装 libminizip-dev 后 Minizip 的检查通过 | skipped |
| 2 | plan | install_package | libminizip-dev | 安装后依赖检查通过 | skipped |
| 3 | plan | set_cmake_option | WITH_XC_AUTOTYPE=ON | configure 使用该选项并通过 | ok |
| 4 | plan | set_cmake_option | WITH_XC_BROWSER=ON | configure 使用该选项并通过 | ok |
| 5 | plan | set_cmake_option | WITH_XC_FDOSECRETS=ON | configure 使用该选项并通过 | ok |
| 6 | plan | set_cmake_option | WITH_XC_KEESHARE=ON | configure 使用该选项并通过 | ok |
| 7 | plan | set_cmake_option | WITH_XC_NETWORKING=ON | configure 使用该选项并通过 | ok |
| 8 | plan | set_cmake_option | WITH_XC_SSHAGENT=ON | configure 使用该选项并通过 | ok |
| 9 | plan | set_cmake_option | WITH_XC_UPDATECHECK=ON | configure 使用该选项并通过 | ok |
| 10 | plan | set_cmake_option | WITH_XC_YUBIKEY=ON | configure 使用该选项并通过 | ok |
| 11 | diagnose | install_package | libminizip-dev | 安装后重新 configure | ok |


LLM 调用（`audit/llm-calls.jsonl`）：

| 调用 | 阶段 | 模型 | 状态 | 耗时(ms) | 回退 |
|---|---|---|---|---|---|
| llm-0001 | plan | deepseek-flash | ok | 15734 | 否 |
| llm-0002 | diagnose | deepseek-flash | ok | 2036 | 否 |

## 5. 编译、安装与打包

| 阶段 | 状态 | 退出码 | 耗时(s) | 日志 |
|---|---|---|---|---|
| preflight | ok |  | 0.114 |  |
| analyze | ok |  | 0.082 |  |
| plan | ok |  | 15.759 |  |
| install | skipped |  |  |  |
| configure | ok | 0 | 4.51 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/logs/configure.log |
| build | ok | 0 | 126.762 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/logs/build.log |
| install-stage | ok | 0 | 0.036 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/logs/install.log |
| package | ok | 0 | 8.849 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/logs/package.log |
| artifacts | ok |  | 0.027 |  |
| software-profile | ok |  | 30.053 |  |
| verify | ok |  | 13.016 |  |


`.deb` 信息：

| 字段 | 值 |
|---|---|
| 文件 | /data/work/adapt/m2-scenarios/b-minizip-diagnose/dist/keepassxc_2.7.4-1kylin1_amd64.deb |
| SHA256 | 3d741efaa99224b94f88f42b084e1ab28f0ecbdf44619a19c24b332fc197a2fc |
| Package | keepassxc |
| Version | 2.7.4-1kylin1 |
| Architecture | amd64 |
| Depends | libargon2-1 (>= 0~20171227), libbotan-2-12, libc6 (>= 2.29), libgcc-s1 (>= 3.0), libminizip1 (>= 1.1), libpcsclite1 (>= 1.3.3), libqrencode4 (>= 3.2.0), libqt5concurrent5 (>= 5.6.0~rc), libqt5core5a (>= 5.12.2), libqt5dbus5 (>= 5.0.2), libqt5gui5 (>= 5.11.0~rc1) \| libqt5gui5-gles (>= 5.11.0~rc1), libqt5network5 (>= 5.0.2), libqt5svg5 (>= 5.6.0~beta), libqt5widgets5 (>= 5.11.0~rc1), libqt5x11extras5 (>= 5.6.0), libstdc++6 (>= 5.2), libusb-1.0-0 (>= 2:1.0.8), libx11-6, zlib1g (>= 1:1.1.4) |
| Installed-Size | 26897 |
| 文件数 | 58 |

## 6. 产物识别与软件画像

| 产物 | 数量 | 说明 |
|---|---|---|
| 可执行文件 | 3 | ELF，位于 usr/bin 等 |
| .desktop | 1 | 应用菜单入口 |
| 图标 | 9 | hicolor 主题 |
| AppStream | 1 | 元数据 |
| 库 | 1 | 运行时库 |
| 翻译 | 41 | .qm |


软件画像：

| 要素 | 值 |
|---|---|
| 名称 | KeePassXC |
| 标识 | org.keepassxc.KeePassXC |
| 版本 | 2.7.4 |
| 厂商 | KeePassXC Team |
| 许可证 | GPL-3.0+ |
| 主页 | https://keepassxc.org |
| 分类 | Utility;Security;Qt; |
| 桌面入口 | keepassxc %f |
| 图标 | keepassxc |
| 界面文件 | 59 |
| 窗口/对话框 | 12 |
| 动作 | 81 |
| 主窗口菜单 | 0 |
| 运行时库 | 0 |
| 缺失库 | 0 |


画像完整度：

| 检查项 | 结果 |
|---|---|
| identity.name | PASS |
| identity.version | PASS |
| identity.summary | PASS |
| identity.license | PASS |
| identity.homepage | PASS |
| desktop.file | PASS |
| desktop.exec | PASS |
| desktop.icon | PASS |
| desktop.categories | PASS |
| binary.main | PASS |
| binary.sha256 | PASS |
| runtime.deps | PASS |
| ui.windows | PASS |
| ui.actions | PASS |
| features | PASS |

## 7. 验证与自测

| 检查 | 结果 | 证据 |
|---|---|---|
| deb 可解析 | PASS | verify.json |
| 安装冒烟 | PASS | /data/work/adapt/m2-scenarios/b-minizip-diagnose/logs/install-deb.log |
| 启动版本 | PASS | KeePassXC 2.7.4-snapshot |
| desktop 校验 | PASS | /data/work/adapt/m2-scenarios/b-minizip-diagnose/stage/usr/share/applications/org.keepassxc.KeePassXC.desktop: hint: value item "Security" in key "Categories" in group "Desktop Entry" can be extended with another category among the following categories: Settings, or System |
| LLM 诊断 | 1 条 | diagnosis/ |
| ldd 缺失库 | PASS |  |

## 8. 限制、合规与复现

- 软件画像的界面结构来自 `.ui` 与源码静态解析，未启动 GUI 抓运行时控件树；报告已标注 `ui.source=static`。

- `.deb` 由暂存树 + `dpkg-deb` 生成，未做签名与仓库发布；依赖字段由 `dpkg-shlibdeps` 或 `ldd` 回退生成。

- 构建资源受限（3.8 GB 内存 + swap），默认 `-j2`，OOM 时自动降 `-j1` 并重试。

- LLM 若启用，只发送 Tier-1 结构化字段，不发送源码与原始日志；调用审计见 `audit/llm-calls.jsonl`。

- 本次使用的 LLM：deepseek / `deepseek-flash`；调用 1 次，采纳 9 项，回退 False 次；脱敏报告见 `audit/redaction-report.json`。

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
