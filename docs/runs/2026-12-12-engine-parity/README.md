# 2026-12-12 双引擎对照（legacy vs next）

## 结论

`scripts/compare_engines.py` 对比结果为 **0 差异**：

```text
一致：state/plan/verify/profile/report/decision-log 无差异
```

对比对象：

| 运行 | 引擎 | 输出目录 |
|---|---|---|
| 本次 | `legacy`（`AdaptPipeline.run`） | `/data/work/adapt/kpxc-legacy2` |
| 基准 | `next`（`Engine` + `LegacyBackend`，默认） | `/data/work/adapt/kpxc` |

两次构建的产物等价：`status=ok`、画像核心 10/10 + GUI 5/5、
`.deb` 58 文件、`Installed-Size 26897`、Depends 与 CMake 参数一致。

## 过程中发现并修复

1. **首轮 legacy 对照出现 5 处 runtime 差异**：`ldd` 偶发返回「不是动态可执行文件」。
   同一二进制（BuildID `db9546eb…`）随后手动 `ldd` 两次均 `exit=0`，判定为偶发。
   修复：`runtime_deps` 对 `ldd` 非 0 结果重试一次，仍失败则走 `readelf` 回退。
2. **对照脚本自身的过期断言**：硬编码了 `15 / 15`、`4.78`、`373` 三个 12-10 口径的数字。
   现在改为结构性检查（章节数、软件/版本字段、必须段落），不再比较耗时/大小。
3. **离线回放路径**：新增 `--legacy-root` / `--next-root`，并让路径归一化同时支持
   Linux 正斜杠与 Windows 反斜杠，方便在宿主上复核 VM 证据。

## 命令

```bash
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/kpxc-legacy2 --adapt --yes --engine legacy \
  --feature-mode full --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap-kpxc/env-manifest.json

python3 scripts/compare_engines.py \
  --legacy /data/work/adapt/kpxc-legacy2 \
  --next /data/work/adapt/kpxc
```

## 文件

```text
state.json
plan.json
verify.json
software-profile.json
report.md
```
