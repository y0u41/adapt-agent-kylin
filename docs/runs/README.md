# 运行证据归档

> **证据政策（2026-12-25 负责人决定，覆盖同日早先的“只留 Markdown 摘要”清理）**
> 复赛评分明确包含“专家评审（含过程日志审查）”“运行日志核验”“复现运行核验”。
> 因此 `docs/runs/` **同时保留**每轮的可读摘要与原始证据：`state.json`、`plan.json`、
> `decision-log.jsonl`、`verify.json`、`software-profile.json`、`logs/*.log`、`audit/llm-calls.jsonl`、
> `escalate.json` 等。原始证据随仓库与 `adapt-agent-submit.zip` 一起交付评委，不再只留摘要。
>
> 只排除体积大且可重建的 `build/`、`stage/`、`dist/`、源码与 `.deb` 二进制本身（见 `.gitignore`）。
> 敏感信息门禁：`scripts/scan_repo.py` 与 `scripts/make_submit_bundle.py` 对全部入库/入包文件扫描；
> 模型密钥只允许放在本地配置或环境变量中，任何证据目录都不得出现。

## 目录约定

| 文件 | 内容 |
|---|---|
| `<轮次>/README.md` | 该轮结论、命令、关键字段、证据位置 |
| `<轮次>/state.json`、`plan.json`、`verify.json` | 工具落盘的状态、构建计划、验证结果 |
| `<轮次>/decision-log.jsonl` | 决策五元组（动作 / 证据 / 理由 / 预期 / 结果） |
| `<轮次>/logs/*.log` | `configure` / `build` / `install` / `package` / `package-deps` / `install-deb` 等过程日志 |
| `<轮次>/escalate.json` | 失败时带证据的交接文件（不产出半成品 `.deb`） |
| `2026-12-14-release/<project>/report.md` | 发布轮工具生成的完整 8 章适配报告（样例） |
| `<轮次>/selftest/selftest.md` | 两次运行对比（如有） |
| `eval-metrics.md`、`eval-metrics-v04.md` | 决策质量指标摘要 |

## 已有归档

| 目录/文件 | 内容 |
|---|---|
| `2026-12-08-pre-bootstrap/` | bootstrap 上线前的旧证据（仅作回溯，非验收） |
| `2026-12-08-m1/` | M1 闭环：bootstrap 门禁、minimal/full 构建、安装验证 |
| `2026-12-08-m2/` | M2：LLM 评审/诊断、受控场景 A/B/C、离线回归、`audit/llm-calls.jsonl` |
| `2026-12-09-selftest/` | M3 首次一致性对比（旧 bundle，仅作参考） |
| `2026-12-09-clean-ab/` | **M3 严格 clean A/B：0 阻断 / 0 警告，11 项一致** |
| `2026-12-10-rebuild/` | 环境重建：`10-clean` 重拍后 bootstrap + full，manifest 哈希一致 |
| `2026-12-11-jq/` | Autotools 项目 jq 1.7.1 |
| `2026-12-11-libmpdclient/` | Meson 项目 libmpdclient 2.20 |
| `2026-12-11-lz4/` | Make 项目 lz4 1.9.4 |
| `2026-12-11-zlib/` | CMake 库项目 zlib 1.3.1，`Replaces` 解决文件冲突 |
| `2026-12-12-escalate/` | 两次真实失败均产出 `escalate.json` |
| `2026-12-12-engine-parity/` | legacy vs next 双引擎对照：0 差异 |
| `2026-12-12-keepassxc-v04/` | v0.4 在 `10-clean` 上复跑 KeePassXC，与 12-10 基线一致 |
| `2026-12-12-release/` | v0.4.0 首轮发布：5/5，但 KeePassXC Depends 只有 11 项（保留为根因证据） |
| `2026-12-14-release/` | **修复后发布轮**：五项目 5/5、全部安装成功；KeePassXC Depends 19 项、`.deb` 4,782,948 B；含五份完整报告与原始日志/决策/画像/验证 |
| `2026-12-22-verify/` | 2026-12-22 独立复跑验证摘要（`.deb` 4,781,800 B、Depends 19 项、画像 15/15） |
| `eval-metrics-v04.md` | v0.4 发布轮指标：5 次构建一次通过率 100%，决策全部回填 |

## 归档原则

- 每轮保留结论 + 可审计的原始 JSON/JSONL/日志；不复制 `build/`、`stage/`、`dist/` 与源码；
- 还原快照前先把产物/摘要搬出 VM（`/data/work` 在 VM 磁盘上，会被一并回滚）；
- 报告里的数字必须能在对应原始证据中找到：
  - `docs/runs/2026-12-14-release/kpxc/state.json` → `status=ok`、构建耗时、`.deb` 大小、`Depends` 19 项、LLM 调用 0 次；
  - `docs/runs/2026-12-14-release/kpxc/logs/package-deps.log` → `dpkg-shlibdeps` 实际输出（无 fallback）；
  - `docs/runs/2026-12-14-release/kpxc/verify.json` → `install_ok=true`、`version_output`、`desktop_ok=true`、`ldd_missing=[]`；
  - `docs/runs/2026-12-14-release/kpxc/software-profile.json` → `completeness_v2` 核心 10/10 + GUI 5/5；
  - `docs/runs/2026-12-14-release/kpxc/decision-log.jsonl` → 标准流程 2 条五元组（`bootstrap skip_install`、`verify install_deb`）；
  - `docs/runs/2026-12-08-m2/` → LLM 调用审计（密钥不入审计）。

## 归档门禁（VM 上执行）

```bash
# bootstrap 门禁
python3 -c "import json; d=json.load(open('/data/work/adapt/bootstrap/bootstrap.json')); assert d['ready'] is True and not d['failures']"
# 画像与验证
python3 -c "import json; p=json.load(open('/data/work/adapt/full/software-profile.json')); c=p['completeness_v2']; print(c['core'], c['gui'])"
python3 -c "import json; v=json.load(open('/data/work/adapt/full/verify.json')); assert v['install_ok'] and not v['ldd_missing']"
grep -c '^## ' /data/work/adapt/full/report.md   # 期望 8
```
