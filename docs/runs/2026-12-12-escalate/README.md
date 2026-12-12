# 2026-12-12 escalate 负向验证

失败必须产出可执行的交接文件，而不是一行报错。这里保留两次真实失败：

## A. 不支持的构建系统（adapt → preflight）

| 项 | 结果 |
|---|---|
| 输入 | 只有 `main.c` 的目录（无 CMake/configure/meson.build/Makefile） |
| 触发命令 | `bash run.sh --src ... --out ... --adapt --yes --allow-unverified --no-install-deps` |
| `state` | `fail` / `failed_phase=preflight` / `escalate=escalate.json` |
| `escalate.phase` | `preflight` |
| `escalate.reason_class` | `unsupported_build_system` |
| 报告 | 8 章，第 8 章含「失败交接（escalate）」 |

## B. 工具版本不足（bootstrap 门禁）

| 项 | 结果 |
|---|---|
| 输入 | libmpdclient 2.22（要求 meson >= 0.56.0，麒麟自带 0.53.2） |
| `bootstrap.ready` | `false` |
| `escalate.phase` | `bootstrap` |
| `escalate.reason_class` | `tool_version` |
| 摘要 | 环境未就绪：工具版本不满足: meson: 0.53.2（要求 >= 0.56.0）；可 pip3 install --upgrade 'meson>=0.56.0' 或改用兼容版本源码 |

## 回归

- `--engine=next` 默认路径此前漏写 `escalate.json`，已修（提交 `3d456d4`），并加单测
  `test_legacy_backend_records_escalate_on_failure`；
- `escalate.json` 的 `first_error_lines` 在无日志阶段（preflight/bootstrap）回退到错误文本本身。

## 文件

```text
esc-detect/state.json
esc-detect/escalate.json
esc-detect/report.md
esc-detect/engine.json
bootstrap-mpd22/bootstrap.json
bootstrap-mpd22/escalate.json
bootstrap-mpd22/env-report.md
```
