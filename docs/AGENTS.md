# AGENTS — 智能体设计与协作规范

> 本文描述**产品内的智能体**（做什么、能给什么权限、怎么交接）。
> 仓库协作规则（人机协作的编码约定）在根目录 `AGENTS.md`，两者不重叠：
> 根目录管"我们怎么写代码"，本文管"工具里的 Agent 怎么工作"。

| 版本 | 日期 | 关联 |
|---|---|---|
| v0.1 | 2026-11-27 | `docs/Tech_Design.md`、`docs/PRD.md`、`docs/Build.md` |

> **现行实现（0.4.0）**：下表的 Builder 已由 `buildsystems/` 适配器承担，Reporter 的 8 章报告在 `adapt_report.py`。编排循环只有 `engine.py`。角色边界仍然有效：模型只做判断，不会就 `escalate`。

---

## 1. 设计立场

1. **模型只做判断，不做执行**。所有副作用由确定性执行层完成。
2. **没有证据不许下结论**。每个动作必须引用日志/文件片段。
3. **不会就上报**。`unknown` / 低置信 / 越界一律走 `escalate`，不猜。
4. **记忆靠文件，不靠对话**。决策写进 `decision-log.jsonl`，下次读回。
5. **可评估**。每个 Agent 的输出都能被自动打分（见第 8 节）。

---

## 2. 角色清单

| 角色 | 是否用 LLM | 职责 | 输出 |
|---|---|---|---|
| Orchestrator | 否 | 状态机、预算、超时、接管 | 运行状态 |
| Profiler | 否 | 源码感知 | `repo-profile.json` |
| Prober | 否 | 环境探测 | `env-snapshot.json` |
| Differ | 否 | 差异建模 | `deps-diff.json` |
| Planner | 是 | 生成构建计划（参数、步骤、风险） | `plan.json` |
| Diagnoser | 是 | 错误分类、根因、建议动作 | `diagnosis.json` |
| Fixer | 否 | 校验并执行动作 | 执行结果 |
| Builder | 否 | 执行构建、采集日志 | 日志 + 退出码 |
| Validator | 否 | 产物校验 | `verify.json` |
| Reporter | 部分 | 汇总成报告（模板为主，LLM 只润色摘要） | `report.md` |

> 只有两个角色调用模型：Planner 与 Diagnoser。这是刻意的——最容易被幻觉污染的地方才需要模型，其余用代码。

---

## 3. 交接协议

```
Profiler ─profile─▶ Differ ─diff─▶ Planner ─plan─▶ Builder
                                           │fail
                                           ▼
                                       Diagnoser ─diagnosis─▶ Fixer
                                           │低置信
                                           ▼
                                        escalate（结束并写报告）
```

交接硬规则：

1. 上游产物必须**落盘**才能交接（不靠内存对象）；
2. 下游只读上游 JSON，不读原始日志（原始日志由 `evidence_ref` 指向）；
3. 任一环节失败，必须写一条 `decision-log` 记录失败原因；
4. 同一 `(phase, target)` 的尝试次数有上限（默认 3）。

---

## 4. 输出契约

### 4.1 Planner 输出 `plan.json`

```json
{
  "build_system": "cmake",
  "generator": "Ninja",
  "build_dir": "build",
  "cmake_args": ["-DCMAKE_BUILD_TYPE=Release"],
  "preconditions": ["qtbase5-dev 已安装"],
  "disabled_features": [],
  "risks": [{"item": "WITH_XC_BROWSER", "reason": "依赖 libmicrohttpd，可选"}],
  "confidence": 0.86
}
```

约束：
- `cmake_args` 中的每个 `-DWITH_*` 必须出现在 profile 的 `cmake_options` 中；
- 不允许出现 `unknown` 依赖对应的开关（先解决依赖，再谈参数）；
- `confidence < 0.6` 直接转人工。

### 4.2 Diagnoser 输出 `diagnosis.json`

```json
{
  "error_class": "E1",
  "error_class_name": "missing_system_package",
  "evidence": [
    {"file": "01-cmake.log", "line": 12, "text": "Could NOT find Botan2 (missing: BOTAN2_LIBRARY)"}
  ],
  "root_cause": "系统缺少 Botan2 开发包",
  "actions": [
    {"type": "install_package", "packages": ["libbotan-2-dev"], "risk": "low"}
  ],
  "confidence": 0.92
}
```

约束：
- `evidence` 至少 1 条，且必须能在日志中定位；
- `actions[].type` 必须在策略库中；
- 包名必须通过 KB 或 `apt-cache policy` 校验，否则降级为 `escalate`；
- `error_class` 必须属于 8 类之一。

### 4.3 决策五元组（强制）

```json
{"action": "...", "evidence": "...", "rationale": "...", "expected": "...", "result": "ok|fail|skipped"}
```

缺任一项的记录视为无效，Reporter 必须标注"证据不全"。

> v0.2 起 `differ` 为每个阻塞项与 `unknown` 项生成五元组（一个待安装包一条），`result` 先记 `pending`；
> 执行结果在复赛由 `fixer` 回填。模型层未接入时，决策日志仍有确定性产物可核查。

---

## 5. 上下文包规范

每次调用模型前由代码组装，不让模型自己"去翻文件"：

```python
context = {
    "task": {"phase": "diagnose", "goal": "...", "constraints": [...]},
    "project": {"build_system": "cmake", "required_deps": [...], "options": [...]},
    "env": {"missing": [...], "versions": {...}},
    "diff": {"blocking": [...], "unknown": [...]},
    "error": {"excerpt": "...", "first_error_line": 12, "class_hint": "E1"},
    "history": [{"seq": 1, "action": "...", "result": "fail"}, ...],
}
```

规则：
- 只给"与当前错误相关"的片段（±10 行），不给整份日志；
- 历史只给最近 5 条，避免模型重复已失败的动作；
- 所有字段可追溯：`excerpt` 必须带文件名与行号。

---

## 6. 提示词模板（v0 草案）

### 6.1 Planner

```
你是开源软件编译适配规划器。只输出 JSON，不要解释。

输入：工程摘要、环境摘要、依赖差异。
任务：给出最小可行构建配置。

硬约束：
1. cmake 参数只能从给定 options 中选择；
2. 存在 missing 依赖时不得建议关闭必需特性；
3. 可选依赖缺失时，优先建议关闭对应特性并在 disabled_features 中说明；
4. confidence 表示你对"一次配置成功"的估计。

输出 schema：{build_system, generator, build_dir, cmake_args, preconditions,
              disabled_features, risks, confidence}
```

### 6.2 Diagnoser

```
你是编译错误诊断器。只输出 JSON。

输入：错误片段（带文件与行号）、工程摘要、已尝试动作。
任务：判定错误类别（E1–E8），给出根因与最多 1 个动作。

硬约束：
1. evidence 必须引用输入片段中的原文，不得改写；
2. 动作类型只能是：install_package / set_cmake_option /
   disable_optional_feature / rebuild_clean / escalate；
3. 包名必须来自依赖映射知识库，否则输出 escalate；
4. 证据不足时输出 escalate，confidence < 0.5。

输出 schema：{error_class, error_class_name, evidence[], root_cause, actions[], confidence}
```

---

## 7. 护栏与升级

| 场景 | 行为 |
|---|---|
| 模型输出非 JSON | 重试 1 次 → 仍失败则 `escalate` |
| 包名不在 KB | 拒绝执行，转 `escalate`，报告注明"疑似幻觉" |
| 动作不在策略库 | 拒绝执行 |
| 轮次 > 3 | 停止，输出已完成部分与阻塞点 |
| 需要改安全相关代码 | 停止，输出补丁建议供人工审阅 |
| 超时/OOM | 降并发重试 1 次，仍失败则 `escalate` |

**升级即产出**：`escalate` 不是失败，而是"带证据的交接"。报告里必须写清：卡在哪、证据是什么、下一步建议。

---

## 8. 评估

| 指标 | 定义 | 目标 |
|---|---|---|
| 决策准确率 | 动作执行后构建前进（不重复同类错误）的比例 | ≥ 80% |
| 幻觉率 | 输出不在 KB/策略库中的动作比例 | 0 |
| 证据完整率 | 带可定位 evidence 的决策比例 | 100% |
| 一次通过率 | 无需人工干预完成构建的比例 | ≥ 80% |
| 平均轮次 | 修复轮次均值 | ≤ 2 |

评估方式：用 `decision-log.jsonl` 离线统计，不靠主观判断。

---

## 9. 反模式（明确禁止）

1. 让模型直接执行 shell；
2. 把整份构建日志塞给模型"自己找问题"；
3. 用自然语言代替结构化输出；
4. 为了"看起来成功"而关闭必需特性；
5. 失败后静默重试同一动作；
6. 报告里写"已解决"但无证据链接。

---

## 10. 扩展约定（复赛/决赛）

新增一个 Agent 时必须补齐：

- 职责与**不做什么**；
- 输入/输出 JSON schema；
- 允许调用的工具白名单；
- 失败与升级条件；
- 评估指标与采集方式；
- 至少一个单元测试（schema 校验）。

复赛新增：`Profiler` 扩展为 `SoftwareProfiler`（元数据、`.desktop`、界面结构），输出 `software-profile.json`；
决赛新增：`CaseGenerator`、`GUIExecutor`、`ReportComposer`，均复用第 4 节契约与第 8 节评估方式。
