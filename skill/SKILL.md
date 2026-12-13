---
name: adapt-agent
description: 在银河麒麟 V10 SP1（X86）上对 C/C++ 开源软件做源码感知、依赖修复、编译、打包、软件画像与适配报告
version: 0.4.0
---

# adapt-agent

## 用途

把开源软件源码变成可验证的 `.deb` 与软件画像，并在构建失败时用可审计的 Agent 决策修复。

当前主线软件：**KeePassXC 2.7.4**；已验证矩阵：CMake、Autotools、Meson、Make 四种构建系统；
目标系统：**银河麒麟桌面操作系统 V10 SP1（X86）**。

## 前置检查

先跑 bootstrap，未通过不要构建：

```bash
bash run.sh bootstrap \
  --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap \
  --profile full
```

检查：

```bash
python3 -c "import json;d=json.load(open('/data/work/adapt/bootstrap/bootstrap.json'));print(d['ready'],d['failures'])"
```

期望 `True []`。

## 一键构建

```bash
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb
```

只重跑验证：

```bash
bash run.sh verify --out /data/work/adapt/full
```

## 输出

```text
<out>/report.md                 8 章适配报告
<out>/dist/*.deb                安装包
<out>/software-profile.json     软件画像（core + GUI 分组计分）
<out>/verify.json               安装/启动/desktop/ldd 验证
<out>/decision-log.jsonl        决策五元组（无 pending）
<out>/audit/llm-calls.jsonl     LLM 调用审计
<out>/diagnosis/                失败诊断 JSON
```

## 边界

- 模型只做规划与诊断，不直接执行 shell；
- 只发送 Tier-1 字段和带行号的短错误片段（脱敏后），不发送源码文件、完整日志、绝对路径、密钥；
- 包名必须来自依赖知识库或 `apt-cache` 校验；
- 不允许关闭必需特性；
- 修不了就 `escalate`，并留下证据。

## 参考

- `references/commands.md`
- `references/boundaries.md`
- `references/examples.md`
