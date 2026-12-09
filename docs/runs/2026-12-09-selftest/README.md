# 2026-12-09 M3 一致性与续跑证据

## 结果

- `selftest.py`：`ok=true`，`failures=0`，`warnings=0`
- 一致项：
  - `state.status`
  - `source_sha256`
  - `plan`
  - `decisions`
  - `artifacts`
  - `profile`
  - `verify`
  - `report.chapters`
  - `deb.fields`
  - `deb.size`
  - `build.duration`
- 断点续跑：第二次同 out 不加 `--fresh`，跳过 7 个阶段，7 条 `resume_skip`。

## 证据

```text
selftest/
  selftest.json
  selftest.md
selftest-a/
  state.json plan.json verify.json software-profile.json report.md
  decision-log.jsonl logs/configure.log logs/build.log
selftest-b/
  同上
resume/
  state.json verify.json decision-log.jsonl
```

## 需要说明的边界

这批 A/B 运行使用的是加入 `input_hash` 之前的 bundle，因此：

- `state.input_hash` 不存在于 A/B；
- 一致性是按 **输出语义** 对比的，不是按输入哈希；
- A/B 是在同一台 VM 上连续跑的，**没有严格还原 `10-clean`**。

M3 计划中的“两次独立 clean 轮次”严格口径还未满足。若比赛材料需要严格证据，
应还原 `10-clean` 后用当前 bundle 再跑 A/B。

> 后续：2026-12-09 上午已完成严格 clean A/B（每轮还原 `10-clean`、bundle
> `ac31f8ab…`、`input_hash` 完整一致），`selftest` 0 FAIL / 0 WARN。
> 见 `docs/runs/2026-12-09-clean-ab/`。本目录仅保留为“语义复现”的中间记录。

## 已满足

- 两次完整 full 构建结果一致；
- 15/15、安装、版本、ldd、报告 8 章一致；
- `.deb` 控制字段一致，大小差 <1%；
- 断点续跑可用，且不改变已有产物。
