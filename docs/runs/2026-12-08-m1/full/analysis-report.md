# 适配分析报告：keepassxc-2.7.4

- 生成时间：2026-12-08 19:29:41
- 源码路径：`/data/work/baseline/keepassxc-2.7.4`
- 构建系统：`cmake`
- 目标环境：Kylin V10 SP1
- 结论：阻塞项 **0** 个，未知映射 **0** 个，可选依赖 0 个

## 1. 概览

| 指标 | 数值 |
|---|---|
| find_package 声明数 | 13 |
| 其中必需 | 9 |
| CMake 最低版本 | 3.3.0 |
| debian 构建依赖 | 0 |
| 已满足 | 12 |
| 缺失 | 0 |
| 版本偏低 | 0 |
| 未知映射 | 0 |

## 2. 构建系统与关键文件

- 构建系统标识文件：`CMakeLists.txt`
- 关键文件：`CMakeLists.txt`, `README.md`, `INSTALL.md`
- 可选开关（前 10 个）：
  - `WITH_TESTS` = ON — Enable building of unit tests
  - `WITH_GUI_TESTS` = OFF — Enable building of GUI tests
  - `WITH_DEV_BUILD` = OFF — Use only for development. Disables/warns about deprecated methods.
  - `WITH_ASAN` = OFF — Enable address sanitizer checks (Linux / macOS only)
  - `WITH_COVERAGE` = OFF — Use to build with coverage tests (GCC only).
  - `WITH_APP_BUNDLE` = ON — Enable Application Bundle for macOS
  - `WITH_CCACHE` = OFF — Use ccache for build
  - `WITH_XC_AUTOTYPE` = ON — Include Auto-Type.
  - `WITH_XC_NETWORKING` = OFF — Include networking code (e.g. for downloading website icons).
  - `WITH_XC_BROWSER` = OFF — Include browser integration with keepassxc-browser.

## 3. 依赖差异

| 依赖 | 状态 | 要求版本 | 对应软件包 | 已装版本 | 证据 |
|---|---|---|---|---|---|
| argon2 | ✅ 满足 | - | libargon2-dev | libargon2-dev=0~20171227-0.2 | CMakeLists.txt [library] |
| Botan2 | ✅ 满足 | - | libbotan-2-dev | libbotan-2-dev=2.12.1-2kylin1k2 | CMakeLists.txt [cmake] |
| Minizip | ✅ 满足 | - | libminizip-dev | libminizip-dev=1.1-8build1-kord4 | src/keeshare/CMakeLists.txt [cmake] (guarded by if(WITH_XC_KEESHARE)) |
| OpenMP | ✅ 满足 | - | - | - | CMakeLists.txt [cmake] |
| PCSC | ✅ 满足 | - | libpcsclite-dev | libpcsclite-dev=1.8.26-3 | CMakeLists.txt [cmake] (guarded by if(WITH_XC_YUBIKEY)) |
| PkgConfig | ✅ 满足 | - | pkg-config | pkg-config=0.29.1-1kylin4 | cmake/FindPCSC.cmake [cmake] (guarded by if(NOT WIN32)) |
| QREncode | ✅ 满足 | - | libqrencode-dev | libqrencode-dev=4.0.2-2 | src/qrcode/CMakeLists.txt [cmake] |
| Qt5 | ✅ 满足 | - | qtbase5-dev, qtbase5-dev-tools, qttools5-dev, qttools5-dev-tools | qtbase5-dev=5.12.12+dfsg-0kylin1k1.66, qtbase5-dev-tools=5.12.12+dfsg-0kylin1k1.66, qttools5-dev=5.12.12-0kylin1k0.2, qttools5-dev-tools=5.12.12-0kylin1k0.2 | CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE)) |
| Qt5X11Extras | ✅ 满足 | 5.2 | libqt5x11extras5-dev | libqt5x11extras5-dev=5.12.12-0kylin1k0.2 | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| Readline | ✅ 满足 | - | libreadline-dev | libreadline-dev=8.0-4 | cmake/FindReadline.cmake [cmake] |
| X11 | ✅ 满足 | - | libx11-dev, libxi-dev, libxtst-dev | libx11-dev=2:1.6.9-2kylin1.6, libxi-dev=2:1.7.10-0kylin1, libxtst-dev=2:1.2.3-1 | src/autotype/CMakeLists.txt [cmake] (guarded by if(UNIX AND NOT APPLE AND NOT HAIKU)) |
| ZLIB | ✅ 满足 | - | zlib1g-dev | zlib1g-dev=1:1.2.11.dfsg-2kylin1.5k0.2 | CMakeLists.txt [cmake] |

## 4. 修复建议（按可执行性排序）

- 未发现缺失的发行版软件包。

## 5. 环境证据

| 项目 | 值 |
|---|---|
| 平台 | linux |
| 内核 | 5.4.18-171-generic |
| 会话 | x11 |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| 根分区可用 | 14.4 GB |
| gcc | 9.3.0 |
| cmake | 3.16.3 |
| ninja | 1.10.0 |
| qmake(Qt) | 5.12.12 |
| 已装软件包数 | 2218 |
| pkg-config 模块数 | 126 |

## 附录：复现方式

```bash
python -m adapt_agent.cli analyze --src /data/work/baseline/keepassxc-2.7.4 --out artifacts/keepassxc-2.7.4
```
