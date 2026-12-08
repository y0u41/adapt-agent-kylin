# 2026-12-08 M2 受控场景验收

环境：麒麟 V10 SP1（X86），3.8 GB 内存 + 4 GB swap，KeePassXC 2.7.4。
LLM：DeepSeek OpenAI 兼容 API，模型 `deepseek-flash`。
真实调用只在 M2 验收轮开启。

## 场景结果

| 场景 | 结果 | 关键数字 |
|---|---|---|
| A 缺 Qt5（`--env` 回放） | 通过 | LLM 1 次，`status=ok`，`pending=0` |
| B KeeShare + minizip | 通过 | 构建 ok，诊断 ok，画像 15/15，安装 `true`，版本有输出 |
| C Coverage + gcovr | 通过 | 构建 ok，诊断 ok，画像 15/15，安装 `true`，版本有输出 |

B/C 都包含：

```text
plan LLM 调用 + diagnose LLM 调用
diagnosis_status = ok
decision-log pending = 0
report.md = 8 章
audit/llm-calls.jsonl 通过合规扫描
```

## M2 门禁对照

- [x] 真实 DeepSeek 调用（`deepseek-flash`）；
- [x] `audit/llm-calls.jsonl` 存在，字段完整；
- [x] 审计扫描无绝对路径、源码标记、Bearer、key；
- [x] Planner 输出过 schema，非法输出有回退；
- [x] 至少 1 个场景由 Diagnoser 处理成功（B/C）；
- [x] 3 个场景均有记录；
- [x] `decision-log.jsonl` 无 `pending`；
- [x] 报告展示 provider + 模型名；
- [x] 报告 8 章；
- [x] M1 离线回归（`ADAPT_LLM=off`，full 15/15）；
- [x] Skill 安装检查（6 个目标全部 `present`）。

## 证据

```text
summary.md
a-plan-llm/
  state.json plan.json report.md decision-log.jsonl audit/
b-minizip-diagnose/
  state.json plan.json verify.json software-profile.json report.md
  decision-log.jsonl audit/ diagnosis/0001-configure.json
c-coverage-diagnose/
  state.json plan.json verify.json software-profile.json report.md
  decision-log.jsonl audit/ diagnosis/0001-configure.json
m1-offline/
  state.json plan.json verify.json software-profile.json report.md
  decision-log.jsonl logs/configure.log logs/build.log
skill-check.md
```

## M1 离线回归

`ADAPT_LLM=off`，full 模式：

```text
status = ok
build = ok
llm.calls = 0
profile = 15/15
install_ok = true
version = KeePassXC 2.7.4-snapshot
ldd_missing = []
report = 8 章
pending = 0
```

证明 M2 的 LLM 接入没有改变无模型时的 M1 行为。

## 备注

- A 是计划级场景，只验证 Planner 的 LLM 评审与审计，不进入编译；
- B 故意移除 `libminizip-dev` 并跳过 install，由 Diagnoser 安装后构建成功；
- C 注入 `WITH_COVERAGE=ON` 并禁用规则修复，由 Diagnoser 关闭覆盖率后构建成功；
- `state.llm` 只记录 plan 阶段；diagnose 调用在 `state.diagnosis` 与 `audit/llm-calls.jsonl` 中。
