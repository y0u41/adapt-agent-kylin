# 2026-12-14 发布轮（v0.4.0，修复后重跑）

## 结论

工具版本 `0.4.0`，在还原后的 `10-clean` 上按 `scripts/final_matrix.sh` 顺序跑五个项目：
**5/5 成功、0 人工干预、全部 `.deb` 安装成功**。KeePassXC 的 Depends 从上一轮的 11 项
恢复到 **19 项**（带版本约束），依赖求解方式为 `dpkg-shlibdeps`（exit 0，无 fallback）。

| 项目 | `.deb` | 大小（B） | Installed-Size | Depends 项 | 画像 | 源码包 SHA256 |
|---|---|---:|---:|---:|---|---|
| kpxc | keepassxc_2.7.4-1kylin1_amd64.deb | 4782948 | 26897 | 19 | 核心 10/10 + GUI 5/5 | `5d3ba02e4fc678c5…` |
| jq | jq_1.7.1-1kylin1_amd64.deb | 1919112 | 12504 | 1 | 核心 8/9 | `478c9ca129fd2e34…` |
| mpd | libmpdclient_2.20-1kylin1_amd64.deb | 119912 | 637 | 1 | 核心 8/9 | `3c5a671e7bc5736c…` |
| lz4 | lz4_1.9.4-1kylin1_amd64.deb | 166960 | 869 | 1 | 核心 8/9 | `0b0e3aa07c8c063d…` |
| zlib | zlib_1.3.1-1kylin1_amd64.deb | 97648 | 387 | 1 | 核心 8/9 | `9a93b2b7dfdac77c…` |

## 源码与清单

| 项目 | manifest hash | 源码 SHA256（目录树） |
|---|---|---|
| kpxc | `38f355ea9fb8b409f527c80ae61b64a113bf610c63079b2f8d44cba40162aa73` | `6a578e207a33f11e58e0e7ad879be6b959a9ecab5a576b6179ab8257dd8bb9ab` |
| jq | `2d5a8df206d149549b61db68a0a75154c8a238af5cb51ca201c11f5559e9498a` | `111d0a9b261f926d9453d30ab8b00c7f132c382c97cee47c3e28850dc3609d79` |
| mpd | `d3ae10db0e05ce828a56be26e7f35b9a9361ec42b07037a6b7ea0f5e54dec26e` | `20313cb9a29fe9462015e00b67dc4caff0dd9efe580cfb7a61481062610f3e04` |
| lz4 | `7c5aeb0970417a5533633c1ebc48eb5ea6a58eebb7ed1f1fe649bfbbc11f731a` | `50d290352d86ec352691d912769dce96ecfe61f69cd30f4e0c2eca5fa006e3de` |
| zlib | `8b40946cdedd24252a58060eaca3d06c143230319175ae351304c8f652ab71b2` | `dfac33fd24a721ee8c94012ab25c28e2bbd184bfbe1cb49b5ec551e27eeb23f1` |

> jq/mpd/lz4/zlib 的 manifest hash 与 12-12 轮不同，是因为项目专属依赖不再套用
> KeePassXC 的 18 个固定包（ADR-0017）；KeePassXC 的 `38f355ea…` 保持不变。

## 本轮修复

- `dpkg-shlibdeps` 失败的根因是：12-11/12-12 轮把自建 `zlib` 包装进系统，
  `/usr/lib/libz.so.1` 遮蔽了系统 zlib，导致 `dpkg-shlibdeps` 以 25 退出；
- 麒麟 `readelf` 受中文 locale 影响输出“共享库：[...]”，原解析器得到空 NEEDED，
  完整性校验失效；现在所有外部命令固定 `LC_ALL=C`，readelf/objdump 不可用即拒绝打包；
- 本轮在清理后的系统上重跑，`kpxc/logs/package-deps.log` 显示 `exit: 0`、无 fallback，
  NEEDED 列表包含全部 Qt5 库。

## 文件

```text
release-summary.md
<project>/state.json plan.json verify.json software-profile.json report.md metrics.json engine.json decision-log.jsonl logs/*.log
bootstrap-<project>/{bootstrap.json,env-manifest.json,env-report.md}
```
