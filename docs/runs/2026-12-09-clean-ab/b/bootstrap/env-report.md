# 环境准备报告（bootstrap）

> 生成时间 2026-12-09T10:22:00+08:00；结论 **通过**。

## 1. 系统

| 项 | 值 |
|---|---|
| OS | Kylin V10 SP1 |
| 内核 | 5.4.18-171-generic |
| 架构 | x86_64 |
| CPU | 6 核 |
| 内存 | 3.8 GB |
| swap | 4.6 GB |
| 输出目录可用 | 13.7 GB |

## 2. 源码审计

| 项 | 值 |
|---|---|
| 构建系统 | cmake |
| find_package 声明 | 13 |
| 外部头文件命中 | 10 |
| 隐藏依赖 | libargon2-dev, libminizip-dev, libpcsclite-dev, libqrencode-dev, libreadline-dev, libusb-1.0-0-dev, libx11-dev, libxtst-dev, qtbase5-private-dev, zlib1g-dev |
| manifest_hash | `53c1cd8624b4f3dac7bdb484ba734ea1e7bcfe47598721741800fb779b41d49c` |

## 3. 校验

| 检查 | 结果 | 说明 |
|---|---|---|
| 软件包 | PASS | 齐全 |
| 头文件 | PASS | 齐全 |
| 命令 | PASS | 齐全 |
| 源码 | PASS | 就绪 |
