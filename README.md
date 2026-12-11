# AI 智能体驱动的开源软件编译适配与自动化测试工具

> 第四届全国先进计算技术创新大赛 · 专题赛 · 任务一
> 目标软件：**KeePassXC 2.7.4** ｜ 环境：银河麒麟桌面操作系统 V10 SP1（X86）

一条命令，把源码变成可安装的 `.deb`，并产出软件画像、安装验证与 8 章适配报告。
复赛为**线下赛**：不提交视频，现场跑通 bootstrap → full → 验收。

## 1. 快速开始

环境要求：麒麟 V10 SP1（X86）、Python ≥ 3.8、可用 apt 源、免密 sudo、内存 ≥ 3.8 GB。

```bash
# 一条命令：bootstrap 门禁 + 分析 + 编译 + 打包 + 安装冒烟
bash run.sh all --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --yes \
  --feature-mode full --jobs 2 --install-deb
```

分步执行（推荐现场演示）：

```bash
# 1) 环境准备：审计依赖、生成 manifest、装缺失包、检查 swap/头文件/命令
bash run.sh bootstrap \
  --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

# 2) 编译适配：门禁不通过会直接拒绝
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb \
  --manifest /data/work/adapt/bootstrap/env-manifest.json
```

通过判据：

```bash
python3 -c "import json;d=json.load(open('/data/work/adapt/bootstrap/bootstrap.json'));print(d['ready'],d['failures'])"
# True []

python3 -c "import json;p='/data/work/adapt/full/';s=json.load(open(p+'state.json'));v=json.load(open(p+'verify.json'));pr=json.load(open(p+'software-profile.json'));print(s['status'],v['install_ok'],v['version_output'],v['ldd_missing'],pr['completeness']['passed'])"
# ok True KeePassXC 2.7.4-snapshot [] 15

grep -c '^## ' /data/work/adapt/full/report.md
# 8
```

## 2. 产物

```text
<out>/report.md                 8 章适配报告
<out>/software-profile.json     软件画像（当前 15/15）
<out>/verify.json               安装 / desktop / ldd 验证
<out>/dist/*.deb                安装包（约 4.78 MB）
<out>/decision-log.jsonl        决策五元组
<out>/bootstrap/                env-manifest.json、bootstrap.json
```

## 3. 已验证结果（2026-12-09 / 2026-12-10）

| 项 | 值 |
|---|---|
| env-manifest | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` |
| bootstrap | `ready=True`，补装 5 个包 |
| full 构建 | `status=ok`，画像 15/15，8 章报告 |
| 安装 | `KeePassXC 2.7.4-snapshot`，`ldd_missing=[]` |
| 一致性 | 两次 clean 运行 11 项对比 0 FAIL |

证据：`docs/runs/2026-12-09-clean-ab/`、`docs/runs/2026-12-10-rebuild/`。

## 4. 目录

```text
run.sh                  一键入口
src/adapt_agent/        工具源码（纯标准库）
skill/                  智能体 Skill 接口
scripts/                出包与自测脚本（4 个）
docs/复赛/              适配报告、统一镜像自测、答辩、提交清单
docs/runs/              运行证据
artifacts/adapt/        adapt-bundle.tar.gz（部署包，不入库）
sources/                KeePassXC 源码包（不入库）
```

## 5. 文档

| 文档 | 内容 |
|---|---|
| `docs/STATUS.md` | 当前进度、剩余工作 |
| `docs/README.md` | 文档索引 |
| `docs/复赛/适配报告.pdf` | 8 章适配报告（提交版） |
| `docs/复赛/统一镜像自测.pdf` | 两次 clean 运行与对比 |
| `docs/复赛/答辩.pdf` | 答辩材料（`.pptx` 同目录） |
| `docs/复赛/提交清单.md` | 线下提交与现场演示清单 |

## 6. 部署到麒麟 VM

把 `artifacts/adapt/adapt-bundle.tar.gz` 拖进 VM，解压到 `~/work/adapt-tools`：

```bash
mkdir -p ~/work/adapt-tools
tar xzf adapt-bundle.tar.gz -C ~/work/adapt-tools
cd ~/work/adapt-tools
python3 -c "import adapt_agent; print(adapt_agent.__version__)"   # 0.3.0
```

> 该包哈希为 `AC31F8AB6C90648C89D4177A89E5573AED66BFE1E4A3C6A6337C249754362EF7`；
> 重新生成会改变哈希，与已归档证据不一致，演示请直接使用现有包。

## 7. 边界

- `.deb` 不承诺字节级可复现（包内含构建时间）；
- 软件画像来自静态解析，不启动 GUI 抓控件树；
- 基线 `10-clean` 含工具链与 Qt 依赖，不是裸系统；
- 复赛为线下赛，不提供视频。
