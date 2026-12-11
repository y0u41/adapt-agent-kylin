# 项目进度（MVP，2026-12-11）

## 1. 状态

| 阶段 | 状态 |
|---|---|
| 初赛 | 已提交（材料与视频已归档，不在此仓库） |
| 复赛 | 备战中，**线下赛无视频** |
| 决赛 | 未开始 |

## 2. 已验证结果

| 项 | 值 |
|---|---|
| 工具版本 | `0.3.0` |
| bootstrap | `ready=True`，`failures=[]`，补装 5 个包 |
| env-manifest | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` |
| full 构建 | `status=ok`，画像 15/15，8 章报告 |
| 安装 | `KeePassXC 2.7.4-snapshot`，`ldd_missing=[]` |
| `.deb` | 4,783,648 B（4.78 MB） |
| 一致性 | 两次 clean 运行 11 项对比 0 FAIL；重建 `10-clean` 后 manifest 一致 |

证据：`runs/2026-12-09-clean-ab/`、`runs/2026-12-10-rebuild/`。

## 3. 交付物

| 交付物 | 位置 |
|---|---|
| 工具与源码 | `run.sh`、`src/adapt_agent/`、`skill/` |
| 一键说明 | `../README.md` |
| 适配报告 | `复赛/适配报告.pdf`（`.docx` 可编辑） |
| 统一镜像自测 | `复赛/统一镜像自测.pdf` |
| 答辩材料 | `复赛/答辩.pdf`、`复赛/答辩.pptx` |
| 提交包 | `dist/submit/adapt-agent-submit.zip`（不入库） |
| 部署包 | `artifacts/adapt/adapt-bundle.tar.gz`（不入库，哈希 `AC31F8AB…`） |

## 4. 剩余工作

1. 按 `复赛/提交清单.md` 核对现场材料；
2. 从 `10-clean` 彩排一遍 bootstrap + full（约 50–70 分钟）；
3. 答辩稿与 PPT 通读，确认无“视频/线上提交”表述；
4. 可选：再跑一轮 A/B 自测，更新 `runs/`。

## 5. 结构

```text
.
├─ README.md             快速开始与产物
├─ AGENTS.md             工作约定
├─ run.sh                一键入口
├─ src/adapt_agent/      工具源码
├─ skill/                智能体 Skill
├─ scripts/              出包、自测、指标（4 个）
├─ docs/
│  ├─ STATUS.md          本文件
│  ├─ 复赛/              报告、自测、答辩、提交清单
│  └─ runs/              证据
├─ artifacts/            部署包（不入库）
├─ dist/                 提交包（不入库）
└─ sources/              源码包（不入库）
```
