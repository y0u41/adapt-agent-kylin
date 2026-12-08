# adapt-agent（AGENTS 风格入口）

如果你的 Agent 只读取 `AGENTS.md`，按下面使用本工具：

1. 先跑环境门禁：

   ```bash
   bash run.sh bootstrap --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/bootstrap --profile full
   ```

2. 检查 `bootstrap.json` 的 `ready=true`；不通过不要构建。

3. 一键构建：

   ```bash
   bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
     --out /data/work/adapt/full --adapt --yes \
     --feature-mode full --jobs 2 --fresh --install-deb
   ```

4. 只重跑验证：

   ```bash
   bash run.sh verify --out /data/work/adapt/full
   ```

边界：

- 模型只做规划与诊断，不直接执行 shell；
- 只发 Tier-1，不发源码/完整日志/绝对路径/密钥；
- 包名必须过依赖知识库或 `apt-cache`；
- 修不了就 `escalate` 并留下证据。

完整说明见 `skill/SKILL.md`。
