# AGENTS.md — 项目工作约定（MVP）

> 本仓库只保留**最小可执行系统**：运行时工具 + 复赛提交材料 + 必要证据。
> 历史文档、初赛资料、测试与辅助脚本已移出（见 git 历史 / `pre-mvp-20261211` 标签）。

## 项目一句话

面向银河麒麟 V10 SP1（X86）的「源码 → 依赖修复 → 编译 → `.deb` → 软件画像 → 适配报告」工具。
目标软件固定为 **KeePassXC 2.7.4**。

## 当前阶段

- 复赛为**线下赛**：不录制、不提交视频；
- 唯一基线快照：`10-clean`；
- 交付物：工具（`run.sh` + `src/adapt_agent/`）、适配报告、统一镜像自测、答辩材料。

## 五条硬规则

1. **先规划再动手**：改动前写清目标、验收标准、风险；计划落在 `docs/`。
2. **MVP 优先**：只保留能验证核心假设的最小闭环，明确不做什么。
3. **证据驱动**：动作 + 证据 + 理由 + 预期 + 结果，结论必须能指到 `docs/runs/`。
4. **复用优先**：先查本地与 git 历史，不重写已有能力。
5. **可复现**：命令脚本化、日志落盘；不靠手工点按与记忆。

## 环境与操作

```bash
# 环境准备（硬门禁）
bash run.sh bootstrap --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

# 编译适配
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes --feature-mode full \
  --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap/env-manifest.json
```

- 每轮从 `10-clean` 还原，不保留 bootstrap/min/full 里程碑快照；
- 不要加 `--archive`：archive 路径会进入 `manifest_hash`；
- 不要装 `gcovr`；`bootstrap` 只在门禁通过后才允许 `adapt`；
- 只改 `src/adapt_agent/` 与 `run.sh`，不要动已归档的提交 PDF。

## 目录

```text
run.sh               一键入口
src/adapt_agent/     工具源码
skill/               智能体 Skill 接口
scripts/             出包与自测（make_adapt_bundle / make_submit_bundle / selftest / eval_metrics）
docs/复赛/           提交材料
docs/runs/           证据
docs/STATUS.md       当前进度
```

## 事实源

- 进度与验收：`docs/STATUS.md`
- 提交与现场演示：`docs/复赛/提交清单.md`
- 环境重建：`docs/复赛/复赛重建执行卡.md`
- 运行证据：`docs/runs/2026-12-09-clean-ab/`、`docs/runs/2026-12-10-rebuild/`
