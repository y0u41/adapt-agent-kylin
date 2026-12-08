# 常用命令

## 环境门禁

```bash
bash run.sh bootstrap \
  --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap \
  --profile full \
  --archive /data/work/baseline/keepassxc-2.7.4.tar.gz
```

## 复核环境

```bash
bash run.sh verify-env \
  --manifest /data/work/adapt/bootstrap/env-manifest.json \
  --profile full
```

## 干跑

```bash
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/dry --adapt --dry-run --yes \
  --feature-mode full
```

## minimal / full

```bash
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/min --adapt --yes \
  --feature-mode minimal --jobs 2 --fresh --install-deb

bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb
```

## 只重跑验证

```bash
bash run.sh verify --out /data/work/adapt/full
```

## LLM 审计（M2 验收轮）

```bash
export ADAPT_LLM=on
export ADAPT_LLM_PROVIDER=deepseek
export ADAPT_LLM_BASE_URL=https://api.deepseek.com/v1
export ADAPT_LLM_MODEL="DeepSeek V4.1 Flash 1017"
export ADAPT_LLM_API_KEY=<key>
```

检查：

```bash
python3 -c "import json;d=json.load(open('/data/work/adapt/full/verify.json'));print(d.get('version_output'))"
wc -l /data/work/adapt/full/audit/llm-calls.jsonl
```
