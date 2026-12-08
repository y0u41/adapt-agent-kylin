# 边界与合规

## 模型能做什么

- 评审规则计划：只做可选调整；
- 诊断构建错误：给出错误类别、根因、一个动作；
- 建议动作类型只允许：
  - `install_package`
  - `set_cmake_option`
  - `disable_optional_feature`
  - `lower_parallelism`
  - `rebuild_clean`
  - `escalate`

## 模型不能做什么

- 直接执行 shell；
- 修改源码；
- 关闭必需特性；
- 使用知识库之外的包名；
- 读取或发送源码、完整日志、绝对路径、密钥；
- 绕过 `schemas.py` 校验。

## Tier-1 数据

允许发送：

- 构建系统、选项名、特性开关名；
- 依赖名、apt 包名、版本号；
- 错误类别、退出码、文件名 basename、行号；
- 脱敏后的首错 ±10 行；
- 最近 5 条动作与结果。

禁止发送：

- 源码内容、补丁；
- 完整构建日志、`CMakeCache.txt` 全文；
- 绝对路径、用户名、主机名、IP；
- 环境变量、API key、token；
- 数据库、密钥、测试样本。

## 失败处理

- 非 JSON / schema 不通过：回退规则计划或升级；
- 包名不在白名单：拒绝执行，升级；
- 连续同类失败：停止，带证据升级；
- 证据不足：`escalate`。

## 审计

`<out>/audit/llm-calls.jsonl` 每行一条调用记录；`<out>/audit/redaction-report.json`
记录脱敏规则命中次数。报告中展示 provider 与具体模型名，不展示 key。
