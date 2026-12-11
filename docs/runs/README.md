# 运行证据（MVP）

只保留复赛材料引用到的三组证据：

| 目录 | 内容 |
|---|---|
| `2026-12-09-clean-ab/` | 严格 A/B：两次 clean 运行 + `selftest` 0 FAIL |
| `2026-12-10-rebuild/` | `10-clean` 重建后 bootstrap + full 复跑一致 |
| `2026-12-08-m2/` | 智能体受控场景与 LLM 调用审计 |

`eval-metrics.md` / `eval-metrics.json`：决策质量指标（适配报告引用）。

## 约定

- `.deb` 只记录路径、大小、SHA256 与 `dpkg-deb -I` 字段，不入库二进制；
- 构建目录（`build/`、`stage/`、`dist/`、`logs/`）不入库；
- 还原快照会回滚 `/data/work`，证据必须先搬出 VM。

## 门禁

```bash
python3 -c "import json;d=json.load(open('bootstrap/bootstrap.json'));assert d['ready'] is True"
python3 -c "import json;d=json.load(open('full/verify.json'));assert d['install_ok'] and not d['ldd_missing']"
python3 -c "import json;d=json.load(open('full/software-profile.json'));assert d['completeness']['passed'] == 15"
grep -c '^## ' full/report.md   # 8
```
