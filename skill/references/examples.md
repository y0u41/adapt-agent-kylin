# 示例

## 1. 第一次构建

```bash
cd ~/work/adapt-tools

bash run.sh bootstrap \
  --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

python3 -c "import json;d=json.load(open('/data/work/adapt/bootstrap/bootstrap.json'));print(d['ready'])"

bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb
```

## 2. 验收

```bash
python3 -c "import json;d=json.load(open('/data/work/adapt/full/software-profile.json'));print(d['completeness']['passed'],d['completeness']['total'])"
python3 -c "import json;d=json.load(open('/data/work/adapt/full/verify.json'));print(d['install_ok'],d.get('version_output'),d['ldd_missing'])"
grep -c '^## ' /data/work/adapt/full/report.md
```

期望：

```text
15 15
True KeePassXC 2.7.4-snapshot []
8
```

## 3. 失败诊断

如果 configure 失败，查看：

```text
<out>/diagnosis/0001-configure.json
<out>/decision-log.jsonl
<out>/audit/llm-calls.jsonl
```

`diagnosis` 中应包含：

- `error_class`（E1–E8）；
- `evidence`（文件名 + 行号 + 脱敏原文）；
- `root_cause`；
- 一个动作；
- `confidence`。

动作执行结果写在 `decision-log.jsonl` 的 `result`。

## 4. 升级

如果看到：

```json
{"action": "escalate", "result": "escalated"}
```

说明工具选择带证据交给人工，不是"失败后静默重试"。按 `diagnosis` 文件里的建议处理。
