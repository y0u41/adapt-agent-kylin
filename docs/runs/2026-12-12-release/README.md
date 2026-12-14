# 2026-12-12 发布轮（v0.4.0，10-clean）

> **历史说明（2026-12-14）**：本轮 KeePassXC 的 Depends 只有 11 项，原因是自建 `zlib`
> 包遮蔽了系统 zlib，导致 `dpkg-shlibdeps` 退出 25。该缺陷已修复并在
> `docs/runs/2026-12-14-release/` 重跑验证（19 项）。本目录保留作为根因证据。

## 结论

工具版本 `0.4.0`，在 `10-clean` 上按 `scripts/final_matrix.sh` 顺序跑五个项目：
**5/5 成功，0 人工干预，全部 `.deb` 安装成功**。

| 项目 | `.deb` | 大小 | Installed-Size | Depends 项 | 画像 | 源码包 SHA256 |
|---|---|---:|---:|---:|---|---|
| kpxc | keepassxc_2.7.4-1kylin1_amd64.deb | 4782460 | 26897 | 11 | 核心 10/10 + GUI 5/5 | 5d3ba02e4fc678c5 |
| jq | jq_1.7.1-1kylin1_amd64.deb | 1917688 | 12504 | 1 | 核心 8/9 | 478c9ca129fd2e34 |
| mpd | libmpdclient_2.20-1kylin1_amd64.deb | 120360 | 637 | 1 | 核心 8/9 | 3c5a671e7bc5736c |
| lz4 | lz4_1.9.4-1kylin1_amd64.deb | 166816 | 869 | 1 | 核心 8/9 | 0b0e3aa07c8c063d |
| zlib | zlib_1.3.1-1kylin1_amd64.deb | 97628 | 387 | 1 | 核心 8/9 | 9a93b2b7dfdac77c |

## 源码与清单

| 项目 | manifest hash | 源码 SHA256（目录树） |
|---|---|---|
| kpxc | `38f355ea9fb8b409f527c80ae61b64a113bf610c63079b2f8d44cba40162aa73` | `6a578e207a33f11e58e0e7ad879be6b959a9ecab5a576b6179ab8257dd8bb9ab` |
| jq | `f892ff8790917cabf2a14dfd5071e60398f7897a9ac09f23bb1675c7b442770d` | `111d0a9b261f926d9453d30ab8b00c7f132c382c97cee47c3e28850dc3609d79` |
| mpd | `ac2f4ba5524f4ba3ae75338e82a14b6471349b7a3feb115ae105cc8be5615c07` | `20313cb9a29fe9462015e00b67dc4caff0dd9efe580cfb7a61481062610f3e04` |
| lz4 | `7094dcd121fbd04a125a0c10d9cfe779b3c06b3e938ed8a49e20826adfac23fb` | `50d290352d86ec352691d912769dce96ecfe61f69cd30f4e0c2eca5fa006e3de` |
| zlib | `c1711f67ccf91a2d51d083efb472de75a34ff7a24ec8a69fdf25a53203cc3bdd` | `dfac33fd24a721ee8c94012ab25c28e2bbd184bfbe1cb49b5ec551e27eeb23f1` |

## 说明

- 源码包 SHA256 记录在各自 `bootstrap-<name>/env-manifest.json#source.archive.sha256`；
- 每轮的 `.deb` 内含构建时间，大小会相差几十字节，属正常；
- jq 首轮 bootstrap 缺 `libtoolize`（`10-clean` 未装 libtool），已修：Autotools 项目由 bootstrap 自动补装 `libtool`；
- 汇总表首轮为空，原因是脚本用 `python3 -` 从 stdin 执行，被 KYSEC 拦截；已改为 `scripts/matrix_row.py`；
- 证据由 `scripts/final_matrix.sh` 一次生成，构建目录与 `.deb` 未入库。

## 文件

```text
release-summary.md
<project>/state.json plan.json verify.json software-profile.json report.md metrics.json engine.json decision-log.jsonl logs/*.log
bootstrap-<project>/bootstrap.json env-manifest.json env-report.md
```
