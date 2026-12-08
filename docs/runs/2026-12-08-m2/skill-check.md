# Skill 安装确认（2026-12-08）

在 VM 上执行：

```bash
python3 scripts/install_skill.py --install
python3 scripts/install_skill.py --check
```

结果：

```text
project-opencode   present   /data/work/adapt-tools/.opencode/skills/adapt-agent
project-claude     present   /data/work/adapt-tools/.claude/skills/adapt-agent
project-generic    present   /data/work/adapt-tools/skills/adapt-agent
user-opencode      present   /home/yu/.config/opencode/skills/adapt-agent
user-claude        present   /home/yu/.claude/skills/adapt-agent
user-codex         present   /home/yu/.codex/skills/adapt-agent
```

6 个目标全部 `present`，说明：

- `skill/SKILL.md` frontmatter 可识别；
- `references/` 与 `adapters/AGENTS.md` 一并安装；
- 项目级与用户级目录都能落盘。
