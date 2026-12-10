# 2026-12-10 复赛环境重建（02-core-deps → 10-clean）

## 背景

初赛录制完成后，复赛基线快照 `10-clean` 被删除；只剩 `01-clean-install`、
`01b-toolchain`、`02-core-deps`。本轮从 `02-core-deps` 还原、清理任务残留后重新拍
`10-clean`，并在其上完整跑了一遍复赛 M1 链路，验证环境与冻结证据一致。

## 执行链

```text
还原 02-core-deps
  → 校验基线（Qt/Botan 在；5 个待补包与 gcovr 不在）
  → 删除 build/build-a、/data/work/{g3,adapt,demo}
  → 关机拍 10-clean
  → 解包 adapt-bundle.tar.gz（0.3.0，SHA256 AC31F8AB…）
  → bootstrap --profile full（不传 --archive）
  → dry-run（隐藏依赖进计划）
  → full：--jobs 2 --fresh --install-deb
  → 验收 + 证据归档
```

关键命令（与 `docs/复赛/复赛重建执行卡.md` R04–R09 一致）：

```bash
bash run.sh bootstrap --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes --feature-mode full \
  --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap/env-manifest.json
```

> 本轮开始时曾误加 `--archive`，导致 `manifest_hash` 变为 `fee1a305…`；
> archive 的路径与 sha256 会进入哈希。去掉后与冻结证据一致。

## 结果

| 项 | 期望 | 实际 | 判定 |
|---|---|---|---|
| `bootstrap.ready` | `True` | `True`，`failures=[]` | 通过 |
| `manifest_hash` | `53c1cd86…` | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` | 一致 |
| 补装包 | 5 个 | qtbase5-private-dev、libminizip-dev、libpcsclite-dev、libreadline-dev、libusb-1.0-0-dev | 通过 |
| `state.status` | `ok` | `ok` | 通过 |
| 画像 | 15/15 | 15/15 | 通过 |
| `verify.install_ok` | `true` | `true` | 通过 |
| `version_output` | 非空 | `KeePassXC 2.7.4-snapshot` | 通过 |
| `ldd_missing` | `[]` | `[]` | 通过 |
| 报告章节 | 8 | 8 | 通过 |
| `.deb` 大小 | 4.7–5.0 MB | 4,783,648 B（4.78 MB） | 通过 |

构建计划：`feature_mode=full`、`-DWITH_XC_ALL=ON`、`disabled_features=[]`、
`unknown_deps=[]`、`--jobs 2`。

`.deb` SHA256：

```text
99b052e65645080ccd3ddde3df589bdd46236141163e17d5d84612fe8bcc249a
```

## 与冻结证据的差异

| 项 | 2026-12-09-clean-ab | 2026-12-10-rebuild |
|---|---|---|
| manifest_hash | `53c1cd86…` | `53c1cd86…`（一致） |
| `.deb` size | 4,783,404 | 4,783,648（+244 B） |
| `.deb` sha256 | `0fa39358…` | `99b052e6…` |
| 工具/源码/依赖 | 0.3.0 / `5d3ba02e…` | 相同 |

复盘：源码、工具、依赖清单完全一致，manifest 哈希可复现；`.deb` 差 244 字节来自
构建时间戳/路径等非确定性元数据，不影响功能与验收。冻结证据仍作为严格 A/B 的依据，
本轮作为“环境重建后可复现”的补充证据。

## 文件清单

```text
bootstrap/bootstrap.json
bootstrap/env-manifest.json
bootstrap/env-report.md
bootstrap/verify-env.json
full/state.json
full/plan.json
full/verify.json
full/software-profile.json
full/report.md
full/artifacts.json
```
