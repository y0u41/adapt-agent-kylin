# Tech Design — 编译适配智能体

| 版本 | 日期 | 关联 |
|---|---|---|
| v0.1 | 2026-11-27 | `docs/PRD.md`、`docs/AGENTS.md`、`docs/Build.md`、`docs/decisions.md` |

> **现行实现（0.4.0）**：阶段循环只在 `src/adapt_agent/engine.py`。构建系统在 `buildsystems/`。依赖知识只经 `kb.py` 读取。下文的 Orchestrator / Builder 是 11 月的角色名，对应今天的 `pipeline` + `engine` + 适配器，不是第二套代码。变更理由见 ADR-0016、ADR-0017。

---

## 1. 设计目标与约束

| 目标 | 设计回应 |
|---|---|
| 决策可信 | 确定性代码取证，模型只做选择与解释 |
| 可复现 | 五份结构化产物 + 环境指纹 + 源码哈希 |
| 可迁移 | 知识库/策略库为数据（JSON），换软件只扩数据 |
| 有边界 | 命令白名单、轮次预算、越界上报 |
| 离线可用 | 分析层不依赖网络与 LLM |

硬约束：
- 目标环境 Linux（麒麟 V10 SP1 X86），构建必须在目标环境内完成；
- 分析层可在 Windows 运行（无 dpkg 时降级为"全部缺失"）；
- 运行时除 Python 标准库外不强制依赖。

---

## 2. 总体架构

```
                    ┌──────────────────────────────────────────┐
                    │            Orchestrator（状态机）          │
                    │  probe→plan→build→diagnose→repair→verify  │
                    │        →report；预算/超时/人工接管          │
                    └───────┬───────────────┬──────────────────┘
                            │               │
        ┌───────────────────▼──┐      ┌─────▼─────────────────┐
        │  感知层（确定性）      │      │  决策层（LLM）          │
        │  profiler  源码声明    │      │  Planner 构建计划       │
        │  prober    环境事实    │      │  Diagnoser 错误→根因    │
        │  differ    差异建模    │      │  ↑ 只输出结构化动作     │
        └───────────┬──────────┘      └─────┬─────────────────┘
                    │                       │
        ┌───────────▼───────────────────────▼─────────────────┐
        │  执行层（确定性 + 白名单）                            │
        │  builder 构建执行 / fixer 策略动作 / validator 产物校验 │
        └───────────────────────┬─────────────────────────────┘
                                │
        ┌───────────────────────▼─────────────────────────────┐
        │  证据层：decision-log.jsonl / report.md / 原始日志      │
        └─────────────────────────────────────────────────────┘
```

**分层原则**：模型永远不直接拼 shell 字符串；它输出 JSON 动作，由执行层校验后执行。

---

## 3. 数据模型（五份产物）

### 3.1 `repo-profile.json`

```json
{
  "root": "/home/kylin/work/src/keepassxc-2.7.4",
  "build_system": "cmake",
  "build_system_files": ["CMakeLists.txt"],
  "cmake_min_version": "3.3.0",
  "find_packages": [
    {"name": "Botan2", "version": null, "required": true, "components": [],
     "guarded_by": null, "file": "CMakeLists.txt", "kind": "cmake"},
    {"name": "argon2", "version": null, "required": true, "components": [],
     "guarded_by": null, "file": "CMakeLists.txt", "kind": "library"}
  ],
  "cmake_options": [{"name": "WITH_XC_AUTOTYPE", "description": "Include Auto-Type.", "default": "ON", "file": "CMakeLists.txt"}],
  "debian_build_depends": ["qtbase5-dev"],
  "apt_hints": ["qtbase5-dev"],
  "key_files": ["CMakeLists.txt", "README.md", "INSTALL.md"],
  "stats": {"cmake_files_scanned": 24, "find_package_total": 13, "required_total": 9}
}
```

`kind` 语义：`cmake`（find_package）、`pkgconfig`（pkg_check_modules）、`library`（find_library）。

### 3.2 `env-snapshot.json`

```json
{
  "platform": "linux",
  "os_release": "Kylin V10 SP1",
  "kernel": "5.4.x",
  "apt": {"qtbase5-dev": "5.15.2+dfsg-9"},
  "pkg_config": {"Qt5Core": "5.15.2"},
  "toolchain": {"gcc": "9.4.0", "cmake": "3.16.3", "ninja": "1.10.0", "qmake": "5.15.2"},
  "session": "x11",
  "resources": {"cpu_count": 4, "mem_total_gb": 3.8,
                "disk_root_free_gb": 12.0, "disk_data_free_gb": 9.5},
  "warnings": []
}
```

### 3.3 `deps-diff.json`

```json
{
  "summary": {"missing": 3, "version_low": 1, "unknown": 0, "optional": 2, "blocking": 4,
              "install_plan": ["libbotan-2-dev", "libargon2-dev"]},
  "items": [
    {"name": "Botan2", "source": "cmake", "status": "missing",
     "apt": ["libbotan-2-dev"], "required_version": null, "installed": {},
     "note": "", "evidence": "CMakeLists.txt [cmake]"}
  ]
}
```

### 3.4 `decision-log.jsonl`（追加写，一行一条）

> v0.2 起由 `differ` 为每个阻塞项（missing / version_low）与 unknown 项生成五元组
> （一个待安装包一条），`result` 固定为 `pending`；执行结果在复赛由 `fixer` 回填。
> 这条产物让"决策可追溯"从文档样例变成可核查文件。

```json
{"seq": 3, "ts": "2026-11-27T19:40:12+08:00", "phase": "diagnose",
 "action": "install_package", "target": "libbotan-2-dev",
 "evidence": "01-cmake.log:12 'Could NOT find Botan2'",
 "root_cause": "E1 missing_system_package",
 "rationale": "Botan2 为 REQUIRED，且知识库映射唯一，风险低",
 "expected": "CMake 配置阶段通过 Botan2 检查",
 "result": "ok", "duration_ms": 8342, "rollback": "apt remove libbotan-2-dev"}
```

### 3.5 构建与校验产物

| 文件 | 内容 |
|---|---|
| `build.log` | 完整 stdout/stderr（含命令与时间戳） |
| `verify.json` | 二进制路径、`ldd` 缺失项、版本字符串、SHA256 |
| `report.md` | 人读报告（8 章） |

---

## 4. 模块设计

| 模块 | 输入 | 输出 | 关键算法 | 失败模式 |
|---|---|---|---|---|
| `profiler` | 源码目录 | `repo-profile.json` | 文件遍历 + 正则 + if/endif 栈 | 超大仓库（上限 400 个 CMake 文件）、生成文件干扰 |
| `prober` | 无 | `env-snapshot.json` | `dpkg-query` / `pkg-config` / 会话与资源 | 非 Linux 降级、命令缺失 |
| `differ` | profile + env + KB | `deps-diff.json` + `decision-log.jsonl` | 映射查找 + 版本比较 + 五元组生成 | 缺映射→`unknown`（不猜） |
| `planner` | profile + diff | 构建计划 JSON | LLM（结构化输出） | 幻觉包名→KB 校验拦截 |
| `diagnoser` | 错误日志 + profile | 分类 + 根因 + 动作 | 规则优先，LLM 兜底 | 误分类→预算内重试，超限上报 |
| `fixer` | 动作 JSON | 执行结果 + 回滚点 | 白名单校验 + 幂等 | 权限不足、源不可用 |
| `builder` | 计划 | 日志 + 退出码 | 子进程 + 超时 + 资源限制 | OOM、超时、磁盘满 |
| `validator` | 二进制 | `verify.json` | `ldd` + `--version` | 动态库路径错误 |
| `reporter` | 全部产物 | `report.md` | 模板渲染 | 证据缺失→显式标注 |

### 4.1 `profiler` 细节

- 跳过目录：`.git`、`build`、`thirdparty`、`node_modules` 等；
- 解析 `find_package(NAME [version] [REQUIRED] [COMPONENTS ...])`；
- 解析 `pkg_check_modules(VAR mod>=ver ...)`，`VAR` 不计入依赖；
- 解析 `find_library(VAR NAMES lib)`；
- **跳过 `Find*.cmake` 内的库探测**（它们是 find_package 的实现细节，重复统计制造噪音）；
- 用 `if(...)/endif()` 栈记录守卫条件，用于区分"总是需要"与"开关打开才需要"。

### 4.2 版本比较

数字段逐段比较，缺失位补 0：`5.12.8 < 5.15`，`1.2 < 1.10`。
发行版版本串（`5.15.2+dfsg-9`）先抽取数字段再比较，避免 `debian revision` 干扰。

---

## 5. 依赖差异模型

| 状态 | 定义 | 处置 | 是否阻塞 |
|---|---|---|---|
| `ok` | 已装且版本满足 | 无 | 否 |
| `missing` | 必需，但包未安装 | 加入安装计划 | 是 |
| `version_low` | 已装但低于声明版本 | 升级源 / 源码构建 / 关闭特性 | 是 |
| `unknown` | 知识库无映射 | 上报人工/LLM 判断 | 是（但不猜） |
| `optional` | 声明为可选（未 REQUIRED 或有守卫） | 提示，不自动安装 | 否 |

设计理由见 `docs/decisions.md` ADR-0001。

---

## 6. 错误分类体系（8 类）

| 类别 | 判定特征（规则） | 典型动作 |
|---|---|---|
| E1 缺系统包 | `Could NOT find <Pkg>`、`fatal error: xxx.h: No such file`、`cannot find -lxxx` | 安装映射包 |
| E2 版本不符 | `requires version X`、`version ... is too old` | 升级 / 降级特性 / 源码构建 |
| E3 缺构建工具 | `cmake: command not found`、`ninja: not found`、`asciidoctor: not found` | 安装工具 |
| E4 CMake 配置错误 | 选项互斥、policy、generator、找不到 project() | 调整参数 / 读 CMake 源码定位 |
| E5 编译错误 | 语法/标准/flags/`-Werror` | 打补丁或调整 flags（需人工确认） |
| E6 链接错误 | `undefined reference`、ABI 不匹配、`-lxxx not found` | 补库 / 调整链接顺序 |
| E7 测试失败 | `ctest` 失败、`make test` 非零 | 记录，不自动改代码 |
| E8 环境限制 | OOM（Killed）、超时、磁盘满 | 降并发 / 清理 / 上报 |

规则优先命中；无法命中时交 LLM 分类，但**LLM 输出必须附带日志证据行**，否则视为低置信，直接上报人工。

---

## 7. 修复策略库

| 动作 | 前置条件 | 风险 | 回滚 |
|---|---|---|---|
| `install_package` | 包名在 KB 中且存在于 apt 源 | 低 | `apt remove` |
| `set_cmake_option` | 选项在 profile 中出现过 | 低 | 重新配置 |
| `disable_optional_feature` | 该依赖状态为 `optional`/`unknown` | 中（功能缺失） | 重新开启并记录 |
| `patch_source` | 补丁由模板库生成，且未触碰安全相关代码 | 高 | `git apply -R` / 备份 |
| `rebuild_clean` | 怀疑缓存污染 | 低 | 无（耗时） |
| `escalate` | 轮次超限或证据不足 | 无 | — |

禁止动作：`rm -rf`、`dd`、`mkfs`、修改 `/etc/apt/sources.list*`、`curl | sh`、提权到 root 的任意脚本。

---

## 8. 编排与预算

```
probe → plan → build ──ok──→ verify → report
                 │fail
                 ▼
             diagnose ──低置信/越界──→ escalate（写报告，结束）
                 │
              fixer（≤1 动作/轮）
                 │
              build（轮次 +1，上限 3）
```

停止条件（任一命中即停）：
1. 构建成功；
2. 修复轮次 > 3；
3. 单步超时（默认 900 s）或总时长 > 30 min；
4. 命中禁止动作 / 证据缺失；
5. 需要修改安全相关代码。

---

## 9. 上下文构造（上下文是王道）

每次调用模型，输入是**显式构造的上下文包**，而不是整段日志：

| 组成 | 内容 | 预算 |
|---|---|---|
| 任务 | 当前阶段目标与约束 | 200 tokens |
| 工程摘要 | 构建系统、必需依赖、关键开关 | 800 tokens |
| 环境摘要 | 已装/缺失关键包、版本 | 400 tokens |
| 差异摘要 | 按状态分组的 top-N 条目 | 800 tokens |
| 错误片段 | 最近的错误行 ± 上下文（去重） | 1500 tokens |
| 历史决策 | 最近 5 条五元组（避免重复试错） | 600 tokens |

超预算策略：先裁剪重复日志，再裁剪 `ok` 条目，最后按"与当前错误相关性"排序截断。

---

## 10. 安全边界

1. **白名单执行**：只允许 `apt-get install`、`cmake`、`ninja`、`make`、`patch`、`ldd`、`readelf`、`dpkg-deb -I` 等；
2. **参数校验**：包名正则 `^[a-z0-9][a-z0-9+.-]+$`；CMake 选项必须出现在 profile 中；
3. **路径约束**：只允许写入 `artifacts/`、构建目录、`/tmp`；
4. **dry-run**：高风险动作先输出"将要执行什么"，可在演示时展示；
5. **不联网执行脚本**：禁止下载并执行远程脚本。

---

## 11. 可复现设计

| 机制 | 实现 |
|---|---|
| 环境指纹 | `sha256(os_release + kernel + gcc + cmake + qt + 包版本列表)` 写入报告 |
| 源码指纹 | 源码包 SHA256 |
| 决策确定性 | 规则优先；LLM 温度 0；同输入同输出 |
| 快照基线 | 每次实验从 `01-clean-install` 快照开始 |
| 产物核验 | 二进制 SHA256 + 版本字符串 + `ldd` 结果 |
| 两次运行对比 | `adapt-agent compare runA runB`（v2） |

---

## 12. 测试策略

| 层级 | 内容 | 现状 |
|---|---|---|
| 单元测试 | profiler 解析、版本比较、差异分类、KB 完整性、决策五元组 | 21 个用例通过 |
| 契约测试 | 每份 JSON 产物符合 schema | 待补 |
| 集成测试 | 干净快照端到端 | D8–D9 |
| 场景测试 | ①缺 `qtbase5-dev` ②可选依赖误判 ③CMake 选项冲突 | D5–D7 |
| 回归测试 | 两次运行结果一致 | D8–D9 |

---

## 13. 演进接口（复赛/决赛复用）

| 后续能力 | 现在预留 |
|---|---|
| 软件画像 | `repo-profile.json` + 产物路径 + `.desktop` 扫描 |
| 用例生成 | 画像作为上下文包；决策日志格式可直接复用 |
| GUI 执行 | 报告中的环境证据（X11、AT-SPI）即执行前置检查 |
| 多软件 | KB 与策略库按 `software` 维度扩展 |

---

## 14. 关键取舍（详见 ADR）

- ADR-0001：三类差异建模，`unknown` 显式暴露；
- ADR-0002：v0 不接 LLM，先做确定性部分；
- ADR-0003：知识库用 JSON，零依赖、可 diff。
