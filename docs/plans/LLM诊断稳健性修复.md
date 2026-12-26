# LLM 诊断稳健性修复（2026-12-26）

## 触发
场景 B 真实调用 2 次成功，但 Diagnoser 输出 `E6 dirty_build_cache` + `rebuild_clean`，且 3 条 evidence 无 line。
根因是 `_run_diagnosis` 把最近 5 条决策（bootstrap 的 5 个装包成功）当历史给了模型；
模型因此认为 libminizip-dev 已安装，转判缓存问题。旧版成功时最后 5 条是 plan 阶段的选项动作，不是装包记录。

## 修复（最小）
1. `agent._diagnosis_attempts`：只把 `phase == "diagnose"` 的修复动作作为 history（最多 5 条）。
2. `diagnoser` 系统提示：明确 evidence 每项必须有整数 `line`、`env.missing_packages` 是当前事实且高于 history。
3. `diagnoser._anchor_evidence`：数字字符串行号转 int；缺失行号时只在 error.excerpt 中做唯一文本匹配回填（不猜）。
4. `context.constraints` 增加当前缺失包优先于历史。
5. 补测试覆盖 history 过滤与行号锚定；重打 adapt-bundle、提交包并同步主机 vm-materials。

## 验收
- 新增测试通过、全量 pytest/门禁通过；
- 主机 `vm-materials/adapt-bundle.tar.gz` 更新为新哈希；
- 用户在 VM 重新解包后重跑段 8，无需重录主片。
