# 2026-12-11 jq 1.7.1（Autotools 首个非 CMake 项目）

## 结论

| 项 | 结果 |
|---|---|
| 源码 | jq 1.7.1（`configure` 预生成，内置 oniguruma） |
| bootstrap | `True []` |
| 构建系统 | Autotools（`configure` → `make` → `make install DESTDIR`） |
| `state.status` | `ok` |
| `.deb` | 1,916,512 B，`jq_1.7.1-1kylin1_amd64.deb` |
| 安装 | `install_ok=true`，`jq-1.7.1` |
| `ldd_missing` | `[]` |
| 报告 | 8 章 |
| 画像 | 旧口径 6/15（CLI 无 desktop/appdata/UI）；core/GUI 新口径随后加入 |

## 环境前置

麒麟 `KySec status: enabled` 时，libtool 编译子进程会被拦截为 `KYSEC: 权限不够`。
构建前执行：

```bash
sudo setstatus softmode
```

工具已在 `bootstrap` 中加入该检测告警。

## 命令

```bash
sudo setstatus softmode

bash run.sh bootstrap \
  --src /data/work/baseline/jq-1.7.1 \
  --out /data/work/adapt/bootstrap-jq --profile full

bash run.sh --src /data/work/baseline/jq-1.7.1 \
  --out /data/work/adapt/jq --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap-jq/env-manifest.json
```

## 文件

```text
bootstrap-jq/bootstrap.json
bootstrap-jq/env-manifest.json
bootstrap-jq/env-report.md
jq/state.json
jq/plan.json
jq/verify.json
jq/software-profile.json
jq/artifacts.json
jq/report.md
jq/decision-log.jsonl
```

> 后续版本会把画像 15 项拆成 core 10 + GUI 5，CLI 项目按 core 计分，GUI 字段标 N/A。
