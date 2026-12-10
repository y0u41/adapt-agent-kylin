# 证据目录状态（2026-12-05 复测后）

> 本目录只放**可用证据**；不可用截图移到 `rejected/`，文件名保持与文档一致。
> 文档中的证据编号（E-01…E-10）以本表为准。

| 编号 | 采集 | 内容 | 状态 |
|---|---|---|---|
| E-01 | 12-05 | 环境预检 `结论: READY`（PASS=15 / FAIL=0 / WARN=2；8 vCPU / 3 GB / `/data` 13 GB） | ✅ 可用 |
| E-01b | 12-04 | 依赖已装时的预检 `NOT READY` | ℹ️ 历史补充，已被 12-05 的 E-01 取代 |
| E-02 | 12-04 | 源码 SHA256 `5d3ba02e…054a10`，11M | ✅ 可用 |
| E-03 | 12-05 | 首处失败：源码目录正确、`CMakeLists.txt:479`、Qt5 缺失、`Configuring incomplete`、`EXIT=1` | ✅ 可用 |
| E-04 | 12-04 | 核心依赖装好后配置通过（`Generating done`、`-DWITH_XC_KEESHARE=OFF`） | ✅ 可用 |
| E-05 | 12-04 | 环境报告：8 vCPU、内核 5.4.18-171、Qt 5.12.12、cmake 3.16.3、ninja 1.10.0 | ✅ 可用（`mem` 行因脚本 bug 为空，已修） |
| E-06 | 11-30 | 场景 B：`Could NOT find Minizip` | ✅ 可用（旧环境） |
| E-07 | 11-30 | 场景 B：装 `libminizip-dev` 后配置通过 | ✅ 可用（旧环境） |
| E-08 | 11-30 | 场景 C：`gcovr not found! Aborting...` | ✅ 可用（旧环境） |
| E-09 | 12-05 | 两次运行比对：PASS 9 / FAIL 0 / SKIP 1；哈希 `253abd5135699997` | ✅ 可用 |
| E-10 | 12-05 | 两次运行现场：两次 EXIT 0/1、1101 目标、时间戳 15:13/15:14 | ✅ 可用 |

## 不可用截图（已移入 `rejected/`）

| 文件 | 原因 |
|---|---|
| `rejected/E-03-wrong-cwd.png` | 12-04：在 `~/桌面` 执行，CMake 报 `source directory ... does not appear to contain CMakeLists.txt` |
| `rejected/E-03-wrong-cwd-1205.png` | 12-05：回滚 `01b` 后**源码目录不存在**（`cd ~/work/baseline/keepassxc-2.7.4` 报“没有那个文件或目录”），仍在 `~/桌面` 执行，报同样的 source directory 错误 |

## E-03 已闭环（12-05 14:14）

最终版本画面同时包含：

- `pwd` = `/home/yu/work/baseline/keepassxc-2.7.4`
- `CMake Error at CMakeLists.txt:479 (find_package)`
- `Could not find a package configuration file provided by "Qt5"`
- `-- Configuring incomplete, errors occurred!`
- `EXIT=1`

G1 的 5 张证据（E-01…E-05）现已全部可用。

## G3 12-05 复跑结果

- `blocking=1`（仅 PCSC）、`unknown=0`、`optional=1`
- 关键包 11 个、依赖版本 9 项、构建目标 1101 个
- `deps-diff.json` 两次哈希相同：`253abd5135699997`
- compare：PASS 9 / FAIL 0 / SKIP 1
- E-09/E-10 已用 12-05 结果重拍；`~/work/g3` 已重打为 `artifacts/g3/g3-out.tar.gz`

> 新环境实测：8 vCPU / 3.8 GB 可用内存 / 根分区 28 GB（15 GB free）/ `/data` 13 GB /
> 内核 5.4.18-171 / Qt 5.12.12 / Botan 2.12.1。与 11-30 环境的 OS、内核、Qt/Botan 版本一致，
> 差异主要是 vCPU 与磁盘容量。
