# 运行证据归档

每次从 `10-clean` 跑完一轮，把证据复制到这里，按轮次建目录：

```text
docs/runs/
  2026-12-09-a/
    bootstrap/
      bootstrap.json
      env-manifest.json
      env-report.md
      verify-env.json
    min/
      state.json
      plan.json
      verify.json
      software-profile.json
      report.md
    full/
      state.json
      plan.json
      verify.json
      software-profile.json
      report.md
    logs-summary.txt
```

## 命名

- `2026-12-09-a`、`2026-12-09-b`：同一天的两个独立 clean 轮次；
- 两次复现对比就取 `a` 与 `b`，不新增快照。

## 已有归档

| 目录 | 内容 |
|---|---|
| `2026-12-08-m1/` | M1 闭环：bootstrap 门禁、minimal/full 构建、安装验证 |
| `2026-12-08-m2/` | M2：LLM 评审/诊断、受控场景 A/B/C、离线回归 |
| `2026-12-09-selftest/` | M3 首次一致性对比（旧 bundle、未严格还原，仅作参考） |
| `2026-12-09-clean-ab/` | **M3 严格 clean A/B：`selftest` 0 FAIL / 0 WARN** |
| `2026-12-10-rebuild/` | 复赛环境重建：`10-clean` 重拍后 bootstrap + full，manifest 哈希与冻结证据一致 |
| `2026-12-11-jq/` | Autotools 首个项目 jq 1.7.1：bootstrap + 构建 + `.deb` + 安装 |
| `2026-12-11-libmpdclient/` | Meson 首个项目 libmpdclient 2.20：`.deb` 118 KB，画像核心 8/9 |
| `2026-12-11-lz4/` | Make 首个项目 lz4 1.9.4：`.deb` 163 KB，画像核心 8/9 |
| `2026-12-11-zlib/` | CMake 库项目 zlib 1.3.1：第 5 个项目，`Replaces` 解决文件冲突 |
| `2026-12-12-escalate/` | 两次真实失败：不支持构建系统、Meson 版本不足；均产出 `escalate.json` |
| `2026-12-12-keepassxc-v04/` | v0.4 默认引擎在 `10-clean` 上复跑 KeePassXC：与 12-10 基线一致，检查点提前达成 |
| `2026-12-12-release/` | v0.4.0 首轮发布：五项目 5/5，但 KeePassXC 的 Depends 只有 11 项（zlib 遮蔽导致的已修复缺陷） |
| `2026-12-14-release/` | **修复后发布轮**：五项目 5/5、全部安装成功；KeePassXC Depends **19 项**、`.deb` 4,782,948 B；含 `package-deps.log` 与决策日志 |
| `eval-metrics-v04.md` | v0.4 发布轮指标：5 次构建一次通过率 100%，bootstrap/安装冒烟决策全部回填 |
| `2026-12-12-engine-parity/` | legacy vs next 双引擎对照：0 差异（含 ldd 偶发与脚本过期断言的修复记录） |

> 还原快照前必须先把证据搬出 VM（`/data/work` 在 VM 磁盘上，会被一并回滚）。


## 只收关键证据

不要复制整个 `stage/`、`build/`、`dist/`：

- `.deb` 只记录路径、大小、SHA256、`dpkg-deb -I` 输出；
- 日志只保留尾部摘要；
- 源码不进仓库。

`.gitignore` 已排除 `docs/runs/**/{build,stage,dist,logs}/`，因此即使误拷大目录也不会入库。

## 门禁检查（归档前自检）

v0.4 起画像按 `completeness_v2` 分组计分；决策日志在标准流程下也必须非空。


```bash
python3 -c "import json; d=json.load(open('bootstrap/bootstrap.json')); assert d['ready'] is True"
python3 -c "import json; d=json.load(open('min/software-profile.json')); assert d['completeness']['passed'] == 15"
python3 -c "import json; d=json.load(open('full/software-profile.json')); assert d['completeness']['passed'] == 15"
python3 -c "import json; d=json.load(open('min/verify.json')); assert d['install_ok'] and not d['ldd_missing']"
python3 -c "import json; d=json.load(open('full/verify.json')); assert d['install_ok'] and not d['ldd_missing']"
grep -c '^## ' min/report.md   # 期望 8
grep -c '^## ' full/report.md  # 期望 8
```
