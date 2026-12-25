# Build — 构建与运行手册

| 版本 | 日期 | 关联 |
|---|---|---|
| v0.1 | 2026-11-27 | `docs/PRD.md`、`docs/Tech_Design.md`、`docs/重建/环境配置指南.md` |

本文覆盖三件事：
1. **本工具**怎么构建、测试、运行；
2. **目标软件**（KeePassXC）在麒麟上的基线构建协议（D2 必须按此执行）；
3. 一键入口、产物目录与排障。

---

## 1. 本工具的构建

### 1.1 环境

| 项 | 要求 | 备注 |
|---|---|---|
| Python | ≥ 3.8 | 仅标准库即可运行；pytest 仅用于开发 |
| OS | Windows / Linux 均可 | 分析层跨平台；构建目标软件必须 Linux |
| 依赖 | 无运行时第三方包 | 知识库为 JSON |

Windows 本机已验证路径：
`%LOCALAPPDATA%\Programs\Python\Python312\python.exe`

### 1.2 安装（开发模式）

```bash
cd <repo>
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux: source .venv/bin/activate
pip install -e .
pip install pytest          # 仅开发
```

国内网络可用镜像：

```bash
pip install -e . -i https://mirrors.aliyun.com/pypi/simple
```

### 1.3 测试

```bash
python -m pytest              # 期望：全绿（2026-12-25：299 项通过，1 项平台用例跳过）
```

当前覆盖：CMake 解析（find_package / pkg_check_modules / find_library）、
`Find*.cmake` 噪音过滤、debian 依赖展开、版本比较、差异分类、unknown 分支、
决策五元组生成、报告环境信息提取；构建系统适配器（CMake/Autotools/Meson）、
画像 core/GUI 计分、bootstrap 源码门禁与 KYSEC 告警。

### 1.3.1 打 VM 验收包

```bash
python scripts/make_dev_bundle.py     # → dist/dev/adapt-agent-v0.4-dev.zip
```

包内写入 `BUILD-INFO`（提交号、打包时间、已注册构建系统）。VM 上先跑：

```bash
bash run.sh --version
```

输出里的 `adapters=` 与 `commit=` 对不上，就说明拿的是旧包——先换包再排查代码。


### 1.4 运行

**复赛全链路（推荐）**：先准备环境门禁，再跑编译；一键命令会依次执行两步。

```bash
bash run.sh bootstrap --src <源码目录> --out <产物目录>/bootstrap --profile full
bash run.sh all --src <源码目录> --out <产物目录> --yes --feature-mode full --jobs 2 --install-deb
# 只重跑验证与报告（不重新编译）：
bash run.sh verify --out <产物目录> --install-deb
```

`bootstrap` 未通过时 `all`/`adapt` 会拒绝启动。可用 `--engine` 兼容旧命令行，但它不再切换编排路径。

**初赛分析模式（仍可用）**：

```bash
adapt-agent analyze --src <源码目录> --out artifacts/<名字>
# 或未安装时：
PYTHONPATH=src python -m adapt_agent.cli analyze --src <源码目录> --out artifacts/<名字>
```

一键入口（分析 + 可选 configure，日志与指纹自动落盘）：

```bash
bash run.sh --src <源码目录> --out artifacts/<名字>
bash run.sh --src <源码目录> --out artifacts/<名字> --configure
```

可选参数：

| 参数 | 用途 |
|---|---|
| `--env snapshot.json` | 回放环境快照，离线重算差异（对比/演示） |
| `--kb demo-kb.json` | 替换知识库，用于复现 `unknown` 分支（见 1.6） |

预期输出：

```
[1/5] 感知源码工程: ...    构建系统=cmake 依赖声明=13（必需 9）
[2/5] 探测环境
[3/5] 差异建模              阻塞=9 未知=0 可选=2
[4/5] 生成决策日志          五元组=12 条（result=pending）
[5/5] 生成报告
```

### 1.5 产物

```
artifacts/<名字>/
├── repo-profile.json    源码感知
├── env-snapshot.json    环境事实
├── deps-diff.json       差异与安装计划
├── decision-log.jsonl   决策五元组（result=pending）
├── report.md            人读报告（5 节 + 附录）
└── logs/                run.sh 生成的阶段日志（configure 时）
```

### 1.6 演示 `unknown`（不猜包名）

```bash
python scripts/make_demo_kb.py --drop Minizip --out /tmp/kb-unknown.json
PYTHONPATH=src python -m adapt_agent.cli analyze \
    --src <源码目录> --out artifacts/demo-unknown --kb /tmp/kb-unknown.json
```

预期：`unknown` 从 0 变为 1，`decision-log.jsonl` 中对应条目动作为 `escalate`，
报告里提示"知识库无映射，需人工确认包名"，不会给出猜测的安装命令。

---

## 2. 目标软件基线构建协议（D2）

> 目的：得到"干净系统 → 失败 → 补依赖 → 成功"的**前后对比证据**。
> 这是方案文档第 1 章与视频开头的原始素材，必须严格按顺序执行。

### 2.0 前提

官方参考清单（出处：`开源软件源码库参考.pdf`，赛题附件）：

| # | 软件 | 版本 | 源码仓库 | 推荐源码包 |
|---|---|---|---|---|
| 1 | KeePassXC | 2.7.4 | github.com/keepassxreboot/keepassxc | `.../archive/refs/tags/2.7.4.tar.gz` |
| 2 | Money Manager Ex | v1.8.0 | github.com/moneymanagerex/moneymanagerex | `.../archive/refs/tags/v1.8.0.tar.gz` |
| 3 | Gnumeric | 1.12.62 | gitlab.gnome.org/GNOME/gnumeric | `download.gnome.org/sources/gnumeric/1.12/gnumeric-1.12.62.tar.xz` |

> 注意：赛题 `.doc` 里的 Gnumeric 链接有笔误（`gnumeric 1.12.62` 中间是空格），以 PDF 的
> `gnumeric-1.12.62.tar.xz` 为准。

实验前提：
- 从快照 `01-clean-install` 开始（未装任何开发包）；
- 源码包：`sources/keepassxc-2.7.4.tar.gz`
  - 大小 11,421,546 字节
  - SHA256 `5D3BA02E4FC678C5107E9259DA32566F109258954CC4DCA5AB62F47A3B054A10`
- 源码获取：VM 内访问 GitHub 大概率不通。用两种方式之一：
  1. 宿主机直接拖拽到虚拟机桌面（需 `open-vm-tools-desktop`）；
  2. 宿主机在 `sources/` 目录运行 `python -m http.server 8000`，VM 内 `wget http://<宿主VMnet8地址>:8000/keepassxc-2.7.4.tar.gz`。
- 全程用 `tee` 留日志，不要只截图。

### 2.1 步骤一：只装基础工具链

```bash
sudo apt update
sudo apt -y install build-essential cmake ninja-build git pkg-config
```

### 2.2 步骤二：故意失败（采集痛点证据）

```bash
mkdir -p ~/work/baseline && cd ~/work/baseline
tar xf ~/Downloads/keepassxc-2.7.4.tar.gz
cd keepassxc-2.7.4
cmake -S . -B build -G Ninja -DWITH_XC_DOCS=OFF 2>&1 | tee ../01-cmake-clean.log
```

预期：`Could not find a package configuration file provided by "Qt5"`。
保留 `01-cmake-clean.log`；统计"人工需要查多少次、装多少个包"。

> 加 `-DWITH_XC_DOCS=OFF` 是为了把首个失败锁定在库依赖上；asciidoctor 的失败单独录 20 秒，
> 作为"缺构建工具（E3）"的证据。

### 2.3 步骤三：按快照阶梯安装依赖

```bash
bash ~/Downloads/setup-kylin-dev.sh --core    # 01b/02 阶段：核心依赖，不含 minizip
bash ~/Downloads/setup-kylin-dev.sh           # 03 阶段：补 minizip + GUI 自动化 + venv
```

分档说明见 `docs/初赛/README.md` 第 2 节与 ADR-0008：
- `--core` 故意不装 minizip，用于触发场景 B；
- 永不安装 gcovr / asciidoctor，分别用于场景 C 与 E3 证据；
- 已移除 `libquazip5-dev`（2.7.4 不使用）。

三个受控场景的精确命令见计划第 5 节。

### 2.4 步骤四：重新配置 + 编译（计时）

```bash
cd ~/work/baseline/keepassxc-2.7.4
/usr/bin/time -f 'CONFIGURE_ELAPSED=%e' cmake -S . -B build -G Ninja -DWITH_XC_DOCS=OFF 2>&1 | tee ../02-cmake-after.log
/usr/bin/time -f 'BUILD_ELAPSED=%e' ninja -C build -j2 2>&1 | tee ../03-ninja.log
ls -lh build/src/keepassxc
```

约束：
- `-j2` 是内存约束（3.8 GB 可用），不是性能建议；
- 失败不要手工修，先记录日志——那是 v1 要自动化的问题。

### 2.5 步骤五：产物校验

```bash
ldd build/src/keepassxc | grep -i 'not found' || echo "ldd OK"
./build/src/keepassxc --version
sha256sum build/src/keepassxc
```

### 2.6 步骤六：采集报告

```bash
bash ~/Downloads/vm-report.sh > ~/report.txt
```

把 `report.txt`、`01-cmake-clean.log` 关键段、耗时与产物哈希回填到 `docs/runs/2026-12-09-clean-ab/README.md`。

---

## 3. 一键入口（已实现）

`run.sh` 已落地，满足：

```bash
bash run.sh --src <源码包或目录> --out <产物目录> [--configure]
```

- 阶段日志：`<out>/logs/analyze.log`、`<out>/logs/configure.log`；
- 分析失败或 configure 失败均返回非 0，并保留现场；
- 结束打印：阻塞数、五元组条数、报告路径、产物目录；
- 失败时额外产出 `escalate.json`：阶段、原因分类、日志尾部、首个错误行、下一步建议；
- `--configure` 只做配置，不进入编译；`--env/--kb` 支持离线回放与 `unknown` 演示。

当前状态：脚本已在仓库中；初赛 G3 的两次运行仍为手工执行，
`run.sh` 在目标麒麟环境的一次完整复跑列入复赛验证清单。

---

## 4. 目录与证据规范

```
artifacts/<run-id>/
├── logs/                  原始日志（按阶段）
├── json/                  五份结构化产物
├── report.md              人读报告
└── verify.json            产物校验
```

命名：`<软件名>-<版本>-<日期>-<序号>`，例如 `keepassxc-2.7.4-20261128-01`。
每个 run 目录必须自包含：换台机器只看这个目录就能理解发生了什么。

---

## 5. 排障

| 现象 | 排查 | 处理 |
|---|---|---|
| `cmake: command not found` | 工具链未装 | 回到 2.1 |
| `Could NOT find Qt5` | 缺 `qtbase5-dev` | 跑 `setup-kylin-dev.sh` |
| `ninja` 被 Killed | 内存不足 | 降 `-j2`/`-j1`，关宿主程序 |
| `undefined reference to ...` | 链接库缺失或顺序问题 | 记录日志，交 Diagnoser 分类（E6） |
| `ldd` 有 `not found` | 运行时库路径 | 记录；复赛打包时处理 RPATH |
| `Meson version is ... but project requires ...` | 工具版本不足 | 升级 meson（如 `pip3 install --upgrade 'meson>=0.56.0'`），或改用与该版本兼容的源码 |
| 报告里 `unknown` 非 0 | 知识库缺映射 | 补 `deps-kb.json`，禁止在代码里硬编码 |
| 麒麟源缺包 | `apt-cache policy <pkg>` | 关闭对应可选特性并在报告说明 |
| 安装 zlib 示例包后系统头文件被替换 | 包在 control 里声明了 `Replaces` | 不需要时 `sudo dpkg -r <包名>`；需要恢复系统文件时 `sudo apt-get install --reinstall zlib1g-dev` |
| Autotools 被 KYSEC 拦截（`权限不够`） | 执行控制拦截 libtool 子进程 | 临时 `sudo setstatus softmode`；构建结束立即 `sudo setstatus enabled` 恢复 |

---

## 6. 提交前检查

- [ ] `python -m pytest` 全绿
- [ ] 干净快照两次运行结果一致（按 `docs/初赛/执行与证据记录.md` 跑，`scripts/g3_compare.py` 无 FAIL）
- [ ] 报告 8 章齐全，无"证据不全"标记
- [ ] 视频中出现的每条命令都能在仓库里找到
- [ ] 材料如实说明模型选型与镜像版本
