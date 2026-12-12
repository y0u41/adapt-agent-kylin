# 2026-12-12 KeePassXC 2.7.4（v0.4 默认引擎，10-clean）

## 背景

通用化改造（适配器分层、core/GUI 计分、工具版本门禁、`escalate`）完成后，
在 `10-clean` 上按 v0.4 默认引擎（`--engine=next`）复跑 KeePassXC，
对照 `runs/2026-12-10-rebuild/` 验证行为未回退，提前完成原定 12-31 的新旧对齐检查点。

## 结果

| 项 | 2026-12-10 基线 | 本次 v0.4 | 判定 |
|---|---|---|---|
| bootstrap | `ready=True` | `ready=True`，`failures=[]` | 一致 |
| manifest hash | `53c1cd86…` | `3b9889de…` | **有差异，见下** |
| 构建状态 | `ok` | `ok` | 一致 |
| `.deb` | 4,783,648 B | 4,783,560 B | 少 88 B（时间戳/压缩） |
| 包名/版本 | `keepassxc` / `2.7.4-1kylin1` | 同 | 一致 |
| 文件数 | 58 | 58 | 一致 |
| Installed-Size | 26897 | 26897 | 一致 |
| Depends | 19 项 | 逐字段相等 | 一致 |
| CMake 参数 | `-G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=OFF -DWITH_XC_DOCS=OFF -DWITH_XC_ALL=ON` | 同 | 一致 |
| 画像 | 15/15（旧口径） | 核心 10/10 + GUI 5/5 | 一致（新口径更细） |
| 安装/启动 | `install_ok=true`，`KeePassXC 2.7.4-snapshot` | 同 | 一致 |
| 报告 | 8 章 | 8 章 | 一致 |

## manifest 哈希为什么变了

v0.4 把 `checks.commands` 从“所有项目都要求 cmake”改为“基础命令 + 当前适配器所需命令”，
`checks.tools` 增加按源码声明的版本下限（ADR-0015）。这两处都进入 manifest 哈希，
所以 `53c1cd86…` → `3b9889de…` 属预期变更，不是环境漂移。

本次 manifest：

```text
manifest_hash = 3b9889de2d4b00f1f9d56069c3e6e5d5229ddafc17d6933a6824f9f7313df0bf
commands = gcc、g++、pkg-config、dpkg-deb、dpkg-shlibdeps、desktop-file-validate、sha256sum、cmake、ninja
tools = gcc any, g++ any, ninja any, cmake >=3.16
```

## 耗时（6 核，3.8 GB）

| 阶段 | 秒 |
|---|---|
| configure | 1.586 |
| build | 121.241 |
| install-stage | 0.037 |
| package | 11.566 |
| software-profile | 10.944 |
| verify | 16.722 |
| **总计** | **162.29** |

## 文件

```text
bootstrap/bootstrap.json
bootstrap/env-manifest.json
bootstrap/env-report.md
full/state.json
full/plan.json
full/verify.json
full/software-profile.json
full/artifacts.json
full/report.md
full/decision-log.jsonl
full/metrics.json
full/engine.json
full/logs/*.log
```

> `decision-log.jsonl` 为空：环境一次就绪、编译一次通过，没有修复动作；
> 失败路径的交接样例见 `runs/2026-12-12-escalate/`。
