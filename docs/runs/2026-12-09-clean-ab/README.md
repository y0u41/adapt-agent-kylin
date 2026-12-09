# 2026-12-09 严格 clean A/B 证据

> 目的：补上 `docs/runs/2026-12-09-selftest/` 的两个缺口——当时用的是加入 `input_hash`
> 之前的旧 bundle，且 A/B 未严格还原 `10-clean`。
>
> 本轮 A/B 都从 `10-clean` 还原后从头跑，使用同一 bundle、同一源码、同一参数、LLM 全关。

## 1. 结论

```text
selftest: {"ok": true, "failures": 0, "warnings": 0}
```

11 项检查全部 OK，无阻断、无警告。

## 2. 固定输入

| 项 | 值 |
|---|---|
| bundle SHA256 | `ac31f8ab6c90648c89d4177a89e5573aed66bfe1e4a3c6a6337c249754362ef7` |
| 工具版本 | `0.3.0` |
| 源码 SHA256 | `16a8719f7652b6f11188298697a3e699b5851a3a83bf07c8ede0f06e201782ee` |
| manifest_hash | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` |
| 参数 | `--feature-mode full --jobs 2 --fresh --install-deb` |
| LLM | 全关（`llm_enabled=false`） |

两轮 `state.input_hash` 完全相同，`input_hash` 本身已包含源码、工具版本、manifest、参数与
LLM 开关，因此“同一输入”是可机器校验的，不靠人工声明。

## 3. 两轮时间线（确为两次独立运行）

| 轮次 | started_at | finished_at | 墙钟耗时 |
|---|---|---|---:|
| B | `2026-12-09T10:22:40+08:00` | `2026-12-09T10:25:27+08:00` | 167.5 s |
| A | `2026-12-09T10:33:37+08:00` | `2026-12-09T10:36:18+08:00` | 161.2 s |

两轮之间执行了一次 `10-clean` 还原，A 的产物与 B 的产物分别位于不同 out 目录。

## 4. 环境基线（`10-clean` 实测，重要）

`10-clean` **不是裸系统**。还原后、bootstrap 之前，以下包已存在：

```text
qtbase5-dev  libbotan-2-dev  libargon2-dev  libxi-dev  libxtst-dev
libqt5svg5-dev  qttools5-dev  qttools5-dev-tools  ninja-build  cmake  g++
```

以下 5 个包不存在，由 `bootstrap` 每轮自动补装（两轮完全一致）：

```text
libminizip-dev  libpcsclite-dev  libreadline-dev  libusb-1.0-0-dev  qtbase5-private-dev
```

其中 `qtbase5-private-dev` 不是 CMake 直接要求的包名，属于隐藏依赖，是“自动依赖修复”的有效样本。

swap：两轮还原后均为 0，`bootstrap` 自动创建 4.6 GB（`min_gb=4`）。

原始探针输出见 `probe-a.txt`（UTF-8 转写）与 `probe-a.gbk.txt`（VM 上的原始字节，GBK）。

## 5. 两轮一致性

| 检查 | A | B | 结果 |
|---|---|---|---|
| state.status | ok | ok | OK |
| source_sha256 | `16a8719f…` | `16a8719f…` | OK |
| plan | full / Ninja / Release / WITH_XC_ALL | 同左 | OK |
| decisions | `[]` | `[]` | OK |
| artifacts | 58 项，9 类 | 58 项，9 类 | OK |
| profile | 15 / 15 | 15 / 15 | OK |
| verify | install ok、`KeePassXC 2.7.4-snapshot`、`ldd_missing=[]` | 同左 | OK |
| report.chapters | 8 | 8 | OK |
| deb.fields | `keepassxc 2.7.4-1kylin1 amd64` | 同左 | OK |
| deb.size | 4,783,404 | 4,780,288 | OK（差 0.065%） |
| build.duration | 125.147 s | 125.930 s | OK（差 0.62%） |

`.deb` 的 SHA256 不同（`0fa39358…` vs `e7ca5a65…`），这是预期行为：M3 只要求
控制字段、文件清单、大小一致，不要求字节级可复现。包内嵌入了构建时间戳等内容。

`decision-log.jsonl` 两轮均为空：full 模式下依赖在 bootstrap 阶段已补齐，构建一次通过，
没有触发诊断/修复，也没有 LLM 调用。

## 6. 目录

```text
2026-12-09-clean-ab/
  README.md
  probe-a.txt / probe-a.gbk.txt    还原后、bootstrap 前的环境探针
  a/ b/
    state.json plan.json verify.json software-profile.json artifacts.json
    report.md decision-log.jsonl
    summary.txt                    关键字段摘要
    install.txt                    bootstrap 补装包清单
    bootstrap/
      bootstrap.json env-manifest.json env-report.md state.json
  selftest/
    selftest.json
    selftest.md
  logs-summary.md                  configure / build 日志尾部
```

完整日志按 `.gitignore` 约定（`docs/runs/**/logs/`）不入库，只保留尾部摘要。

两轮 configure 日志里的构建目录显示为 `/home/yu/work/adapt/selftest-*`，
而 `state.deb.path` 为 `/data/work/adapt/selftest-*`，说明 VM 上 `/data/work` 是
`/home/yu/work` 的软链接。这也是第一次 A 轮产物会被快照还原一并抹掉的原因。

## 7. 本轮的坑与边界

1. **第一次 A 轮证据丢失**：A 跑完后直接还原快照，`/data/work/adapt/selftest-a` 被一起回滚，
   导致 `selftest` 读到空目录、报 8 个 FAIL。判据是 A 列全为 `null` / `0` / `""`。
   结论：**证据必须在还原快照之前搬出 VM**。本轮已改为“每轮结束先打包、再还原”。

2. `selftest.py` 在 run 目录缺失时不会显式报错，而是比较出一堆空值。属于可用性缺陷，
   计划在 M4 换最终 bundle 时补一条前置检查（本轮为保持 bundle 固定，未改代码）。

3. B 轮的还原后探针只记录了终端输出，未落盘为文件；A 轮已补 `probe.txt`。
   B 的“clean”由三条证据支撑：任务目录为空、swap 为 0 被重建、bootstrap 补装同样的 5 个包。

4. 两轮均在同一台 VM、同一快照上完成，未更换硬件或镜像。
