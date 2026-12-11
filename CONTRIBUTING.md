# Contributing

> 这个仓库用于比赛交付，但仍按可维护项目的方式组织。改动请保持“小步、可验证、有证据”。

## 开发环境

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -e ".[dev]"
```

## 提交前自检

```bash
pytest -q
python -m compileall -q src
bash -n run.sh
```

## 约定

1. **先计划后改代码**：行为变更先写清目标、范围、验收标准；
2. **测试先行**：修复 bug 先补一个会失败的测试；
3. **不改已归档证据**：`docs/runs/` 只追加，不覆盖；
4. **不提交产物**：`sources/`、`dist/`、`artifacts/`、`*.deb`、`*.tar.gz` 不入库；
5. **commit 用祈使句**：`feat: ...`、`fix: ...`、`docs: ...`、`chore: ...`。

## 报告问题

请附上：环境（OS / Python / 内存）、命令、完整输出尾部、期望行为。
安全问题不要开公开 issue，见 [SECURITY.md](SECURITY.md)。
