# Orca 协作方案（复赛）

> **历史文档（初赛）**：现行口径见 `docs/README.md` 的「一、现行」；本文中的路径与结论可能已过期，不再维护。

> 目标：用 Orca 的 worker / bot 把复赛拆成可并行、可验收、可回滚的任务，
> 同时避免“多个 agent 同时改同一文件”和“VM 构建互相踩踏”。
> 本文只定分工与协作方式，不启动 worker。

## 0. 先说结论

1. **不要一上来开 6 个 bot。** 先 2 条并行车道 + 1 个只读评审，跑顺后再扩。
2. **先 `git init` 并打基线 tag。** 当前目录不是 Git 仓库；没有 Git，Orca 只能用 `--worktree current`，无法隔离并行修改。
3. **VM 构建必须串行。** 代码 bot 在各自 worktree 改，合并到 `main` 后再由 VM runner 执行；不要让两个 bot 同时跑 `cmake`。
4. **文件所有权先定死。** `pipeline.py`、`cli.py`、`run.sh` 是冲突热点，只允许一个 bot 改，其他 bot 通过消息提需求。
5. **LLM 只发 Tier-1。** 源码、原始日志、完整路径不出网；每次调用写审计。

## 1. 前提与边界

| 项 | 现状 | 建议 |
|---|---|---|
| Git | 当前不是 Git 仓库 | 先 `git init`、提交基线、打 `m1-code` tag |
| VM 访问 | VMware + 共享文件夹 | 配 SSH 密钥登录，bot 才能无人值守跑 VM；否则只能人工中转 |
| 并发 | Orca 建议同时 ≤ 4 个 worker | 第一波 2 个，稳定后 3–4 个 |
| 模型 | 商用 API 已有额度 | key 只放环境变量，不写仓库；worker 不得打印 key |
| 数据合规 | 源码/日志不得出网 | 只发错误类别、包名、版本、文件名、行号、错误码 |
| 作品形态 | 工具 + Skill | Skill 由 agent-bot 负责，不另起一套代码 |

## 2. 角色分工

### 2.1 角色总表

| 角色 | 一句话职责 | 主要产出 | 不做什么 |
|---|---|---|---|
| **Coordinator**（你 + 主会话） | 定优先级、合并、过决策门 | 合并后的 `main`、任务卡、验收结论 | 不替 bot 写实现；不跳过评审 |
| **Build Bot** | 编译链路与依赖修复 | `pipeline` / `planner` / `builder` / `runner` / KB；VM minimal/full 日志 | 不改打包、画像、LLM 模块 |
| **Package & Profile Bot** | `.deb`、产物识别、软件画像 | `packager` / `artifacts` / `software_profile`；画像完整度报告 | 不改 `pipeline` 主流程 |
| **Agent Bot** | LLM 接入、审计、决策回填、Skill | `llm.py` / `agent.py` / `prompts/` / `skill/`；调用审计 | 不直接执行 shell；不发源码/原始日志 |
| **QA Bot** | 测试、两次复现、故障场景 | `tests/`、`scripts/selftest*`、`selftest.md` | 不改业务代码；只提 issue 或补测试 |
| **Docs Bot** | 适配报告、视频脚本、提交包 | `docs/复赛/`、`scripts/make_bundle.py`、`README` | 不改 `src/` |
| **Review Bot** | 只读红队评审 | `docs/复赛/reviews/*.md` | 不写代码、不改文档正文 |
| **VM Runner**（人/SSH bot） | 在麒麟 VM 上执行并回传证据 | `state.json`、`report.md`、日志、`.deb` | 不改代码；不做判断 |

### 2.2 每个角色的详细职责

#### Build Bot（编译修复）

- **使命**：让 `run.sh --adapt` 在麒麟 VM 上稳定跑通 minimal 和 full。
- **负责文件**：
  - `src/adapt_agent/runner.py`
  - `src/adapt_agent/planner.py`
  - `src/adapt_agent/builder.py`
  - `src/adapt_agent/pipeline.py`
  - `src/adapt_agent/cli.py`
  - `src/adapt_agent/data/deps-kb.json`
  - `run.sh`
  - `docs/复赛/执行卡.md`
- **输入**：VM 日志、`state.json`、`deps-diff.json`、`plan.json`。
- **完成标准（DoD）**：
  - minimal：`dist/*.deb` 存在，`verify.json.ldd_missing` 为空，报告 8 章齐全；
  - full：`-DWITH_XC_ALL=ON` 配置/编译成功；
  - 失败有明确首错、修复动作、重试记录。
- **不做**：不改 `packager.py` / `software_profile.py` / `llm.py`；不手工改 VM 里的源码。

#### Package & Profile Bot（打包与画像）

- **使命**：让 `.deb` 可安装、可校验；让软件画像覆盖官方标准要素。
- **负责文件**：
  - `src/adapt_agent/packager.py`
  - `src/adapt_agent/artifacts.py`
  - `src/adapt_agent/software_profile.py`
  - `docs/复赛/画像要素.md`
- **输入**：Build Bot 产出的 `stage/`、`dist/*.deb`、`artifacts.json`。
- **完成标准**：
  - `dpkg-deb -I` 字段完整，`Depends` 可由 `dpkg-shlibdeps` 解释；
  - `dpkg -i` + `keepassxc --version` 通过；
  - 画像覆盖：元数据、桌面入口、可执行文件、运行时依赖、静态 UI、构建特性；
  - 与官方画像要素清单逐项对照（未到手时用自建 15 项清单）。
- **不做**：不改 `pipeline.py` 的阶段顺序；不改 `planner` 的 CMake 参数。

#### Agent Bot（LLM / Agent / Skill）

- **使命**：让 LLM 真正参与规划与诊断，同时满足合规与可审计。
- **负责文件**：
  - `src/adapt_agent/llm.py`（新建）
  - `src/adapt_agent/agent.py`（新建）
  - `src/adapt_agent/prompts/`（新建）
  - `skill/`（新建）
  - `docs/复赛/LLM合规.md`
- **输入**：`plan.json`、`deps-diff.json`、错误片段（±10 行）、`decision-log.jsonl`。
- **完成标准**：
  - 真实 API 调用 ≥ 1 次/轮，失败可回退规则；
  - 请求只含 Tier-1 字段，审计 `audit/llm-calls.jsonl` 可核查；
  - 包名必须过 KB 或 `apt-cache` 校验；
  - 决策五元组 `result` 由 fixer 回填；
  - `skill/SKILL.md` 可被通用智能体加载。
- **不做**：不把源码/原始日志发给模型；不直接执行 shell；不猜包名。

#### QA Bot（测试与复现）

- **使命**：证明“两次干净运行语义一致”，并覆盖受控故障。
- **负责文件**：
  - `tests/`
  - `scripts/selftest.py` / `scripts/compare_runs.py`（新建）
  - `docs/复赛/selftest.md`
- **输入**：两次运行目录、`report.md`、`verify.json`。
- **完成标准**：
  - 连续两次干净运行成功 2/2；
  - 关键语义字段一致（决策序列、版本、配置结果、目标清单、画像关键字段）；
  - 3 个受控场景（缺 Qt5 / KeeShare+minizip / Coverage+gcovr）有结果；
  - `selftest.md` 含环境指纹、源码哈希、命令、指标、差异。
- **不做**：不改业务代码；发现 bug 提给对应 owner。

#### Docs Bot（材料）

- **使命**：把运行结果变成可提交的报告、视频脚本、提交包。
- **负责文件**：
  - `docs/复赛/适配报告.md`
  - `docs/复赛/视频脚本.md`
  - `docs/复赛/一键运行.md`
  - `scripts/make_bundle.py`
  - `README.md`（仅文档段落）
- **完成标准**：
  - 8 章报告，数字可追到日志；
  - 视频脚本 ≤15 分钟，关键步骤不剪辑；
  - 提交包白名单，≤10 MB，不含 `sources/`、`docs/初赛/原始截图/`、缓存。
- **不做**：不改 `src/`；不编造未实测的数字。

#### Review Bot（红队评审）

- **使命**：在提交前挑毛病，尤其是“图上画的 ≠ 代码里有的”。
- **负责文件**：`docs/复赛/reviews/`（只写评审记录）。
- **检查清单**：
  - 架构图/状态机与代码是否一致；
  - LLM 审计是否真的无源码/原始日志；
  - 决策五元组是否 100% 有 `result`；
  - 报告数字是否与 `state.json`/日志一致；
  - 提交包是否含源码或敏感信息；
  - 失败场景是否真的无人值守。
- **输出**：P0（阻断提交）/ P1（应修）/ P2（可选）。

## 3. 文件所有权（防冲突）

| 文件/目录 | Owner | 其他角色 |
|---|---|---|
| `src/adapt_agent/runner.py` `planner.py` `builder.py` `pipeline.py` `cli.py` `run.sh` | Build Bot | 只读；改动走消息 |
| `src/adapt_agent/data/deps-kb.json` | Build Bot | 只读；补映射提 issue |
| `src/adapt_agent/packager.py` `artifacts.py` `software_profile.py` | Package Bot | 只读 |
| `src/adapt_agent/llm.py` `agent.py` `prompts/` `skill/` | Agent Bot | 只读 |
| `tests/` `scripts/selftest*` `scripts/compare_runs.py` | QA Bot | 只读 |
| `docs/复赛/`（除 reviews） | Docs Bot | 只读 |
| `docs/复赛/reviews/` | Review Bot | 只读 |
| `docs/plans/` `AGENTS.md` `pyproject.toml` | Coordinator | 变更需协调 |

**冲突热点**：`pipeline.py`、`cli.py`、`run.sh`、`pyproject.toml`、`README.md`。
原则：**一个文件同一时间只有一个 owner**；其他 bot 用 `send` 提需求，不直接改。

## 4. 任务 DAG

| ID | 任务 | Owner | 依赖 | 验收 |
|---|---|---|---|---|
| T0 | Git 基线：`git init`、`.gitignore`、首次提交、`m1-code` tag | Coordinator | — | `git status` 干净；tag 存在 |
| T1 | VM minimal 全链路 | Build + VM Runner | T0 | `.deb` + 报告 + `ldd_missing=[]` |
| T2 | VM full 全链路 | Build + VM Runner | T1 | `WITH_XC_ALL=ON` 成功 |
| T3 | `.deb` 硬化与安装冒烟 | Package | T1 | `dpkg -i` + `--version` 通过 |
| T4 | 软件画像补全 | Package | T1 | 自建 15 项 ≥ 13；官方清单到手后 100% |
| T5 | LLM provider + Tier-1 审计 | Agent | — | 审计无源码/原始日志；离线回退可用 |
| T6 | Planner / Diagnoser 接入 | Agent | T5, T1 | 真实调用；决策可回填 |
| T7 | 受控故障自动修复 | Build + Agent | T6 | 3 场景有结论 |
| T8 | 两次干净运行 + `selftest.md` | QA | T2, T3 | 2/2；语义字段一致 |
| T9 | Skill 包 | Agent | T6 | `SKILL.md` 可加载 |
| T10 | 8 章适配报告 | Docs | T3, T4, T8 | 数字可追溯 |
| T11 | 提交包 + 视频脚本 | Docs | T10 | ≤10 MB；无源码 |
| T12 | 红队评审 | Review | T3, T4, T6, T8 | 无 P0 |
| T13 | 冻结、tag、提交 | Coordinator | T11, T12 | tag + zip + 镜像 |

### 并行波次

- **Wave 0**：T0 → T1（先跑通，其他都等这个结果）。
- **Wave 1**（≤4 并发）：T2（VM）、T3（打包）、T4（画像）、T5（LLM）。
- **Wave 2**：T6、T8、T9、T12（按依赖）。
- **Wave 3**：T7、T10、T11。
- **Wave 4**：T13 冻结。

> VM 是单资源：T1/T2/T7/T8 不能同时跑。由 Coordinator 发“VM 令牌”，拿到令牌的 bot 才能执行。

## 5. 决策门

| 门 | 时点 | 通过条件 | 不通过 |
|---|---|---|---|
| G1 | T1 后 | minimal 产出可安装 `.deb`；报告 8 章 | 停止扩线，先修编译 |
| G2 | T3/T4 后 | `.deb` 安装启动；画像 ≥ 自建清单 13/15 | 补打包/画像，不接 LLM |
| G3 | T6/T7 后 | 真实 LLM 调用；审计合规；决策有 `result` | 回退规则版，修合规 |
| G4 | T8 后 | 两次运行 2/2；语义一致 | 修稳定性，不录视频 |
| G5 | T11 后 | 包 ≤10 MB；无源码；证据路径全 | 重新打白名单包 |
| G6 | T12 后 | 无 P0；P1 有处理结论 | 不提交 |

## 6. Orca 操作约定

### 6.1 初始化（只做一次）

```powershell
cd "<仓库根目录>"
git init
git add .
git commit -m "chore: baseline before orca workers"
git tag m1-code
```

> `.gitignore` 已排除 `artifacts/`、`sources/`、`__pycache__`、`.pytest_cache`；
> 首次提交前确认 `git status` 不含源码包、截图、API key。

### 6.2 启动 worker

```powershell
orca orchestration worker-start `
  --environment local `
  --worktree new-child `
  --name lane-build `
  --agent <agent-id> `
  --spec-file .orca/tasks/T1-build-minimal.md
```

- `--worktree new-child` 需要 Git；每个 lane 一个 worktree，互不覆盖。
- 第一波最多 2 个；稳定后 3–4 个。
- 独立任务在同一条 shell 命令里并发启动，然后结束回合，等 Orca 唤醒。
- 不要把 VM 任务和代码任务混在同一个 worktree；VM 只跑合并后的 `main`。

### 6.3 任务卡模板

```text
角色：<Build/Package/Agent/QA/Docs/Review>
目标：<一句话，可验收>
背景：<项目现状、相关文件、已知日志>
允许修改：<文件/目录白名单>
禁止修改：<冲突热点/其他 owner 文件>
输入：<JSON/日志/路径>
验收：<命令 + 期望输出 + 证据文件>
完成后：用 worker_done 报告“改了什么、跑了什么、结果、阻塞”。
```

### 6.4 沟通与合并

- 修 bug：`orca orchestration send --to dispatch:<id> --subject "<topic>" --body "<message>"`。
- 读 worker：`orca orchestration worker-read --dispatch <id>`。
- 合并：Coordinator 在 `main` 上 cherry-pick / merge；合并后跑 `pytest` + `bash -n run.sh`。
- 不轮询、不写 watch 脚本；Orca 会唤醒。
- worker 报 `worker_done` 后，Coordinator 只信证据，必要时复跑关键检查。

## 7. 第一周建议排期

| 天 | 动作 | 产出 |
|---|---|---|
| D1 | T0 Git 基线；配 VM SSH；写 T1/T5 任务卡 | 仓库 + tag + SSH 可用 |
| D1–D2 | 启动 Build Bot（T1）+ Agent Bot（T5） | minimal 结果；LLM provider 骨架 |
| D3 | G1；启动 Package（T3/T4）+ QA（T8 预备） | `.deb` 校验；画像初版 |
| D4 | 启动 T2 full；Agent 接 T6 | full 结果；真实 LLM 调用 |
| D5 | T7 受控场景；Review 预审 | 3 场景结论；P0/P1 清单 |
| D6–D7 | T8 两次运行；Docs 起报告 | `selftest.md`；报告初稿 |

## 8. 风险与对策

| 风险 | 对策 |
|---|---|
| 没有 Git，worktree 无法隔离 | 先 T0；否则只能 `--worktree current`，串行改 |
| 两个 bot 改同一文件 | 文件所有权 + 冲突热点只读 |
| VM 同时构建 OOM/踩踏 | VM 令牌；一次只跑一个构建；`-j2` + swap |
| bot 无法访问 VM | 配 SSH 密钥；否则人工中转共享文件夹 |
| LLM 外发源码/日志 | Tier-1 白名单 + 审计 + Review 抽查 |
| worker 跑偏/改多 | 任务卡写死“允许修改/禁止修改”；Review 兜底 |
| 文档与代码不一致 | Docs Bot 只在 G4 后定稿；Review 对照图/代码 |
| API key 泄漏 | 只放环境变量；任务卡禁止打印；提交包扫描 |

## 9. 不建议的做法

- 不要一开始就开 6 个 bot 并行改代码。
- 不要让 bot 直接在 `main` 上改（除非只有一个 bot）。
- 不要让两个 bot 同时跑 VM 构建。
- 不要让 Docs Bot 在代码冻结前写死数字。
- 不要把 `sources/`、`docs/初赛/原始截图/`、`artifacts/` 提交进仓库。
- 不要用“模型说可以”代替 `dpkg -i`、`ldd`、`pytest` 的实测证据。
