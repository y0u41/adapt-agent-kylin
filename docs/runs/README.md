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

## 只收关键证据

不要复制整个 `stage/`、`build/`、`dist/`：

- `.deb` 只记录路径、大小、SHA256、`dpkg-deb -I` 输出；
- 日志只保留尾部摘要；
- 源码不进仓库。

`.gitignore` 已排除 `docs/runs/**/{build,stage,dist,logs}/`，因此即使误拷大目录也不会入库。

## 门禁检查（归档前自检）

```bash
python3 -c "import json; d=json.load(open('bootstrap/bootstrap.json')); assert d['ready'] is True"
python3 -c "import json; d=json.load(open('min/software-profile.json')); assert d['completeness']['passed'] == 15"
python3 -c "import json; d=json.load(open('full/software-profile.json')); assert d['completeness']['passed'] == 15"
python3 -c "import json; d=json.load(open('min/verify.json')); assert d['install_ok'] and not d['ldd_missing']"
python3 -c "import json; d=json.load(open('full/verify.json')); assert d['install_ok'] and not d['ldd_missing']"
grep -c '^## ' min/report.md   # 期望 8
grep -c '^## ' full/report.md  # 期望 8
```
