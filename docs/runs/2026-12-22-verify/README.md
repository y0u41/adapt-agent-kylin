# 2026-12-22 独立复跑验证摘要

> 原始证据包 `verify-evidence.tar.gz` 按“文档库仅保留 .md”规则移除，本文件保留可核验摘要。
> 运行平台：银河麒麟 V10 SP1（X86，6 核，3.8 GB 内存 + 4.6 GB swap）。

## 结论

- `bootstrap`：`ready=True`，`failures=[]`，`warnings=[]`，自动补装 5 个包；
- `state.status=ok`，2026-12-22 19:26:30 → 19:29:34，总耗时 **184.098 s**，其中构建 **121.569 s**；
- `.deb`：`keepassxc_2.7.4-1kylin1_amd64.deb`，**4,781,800 B**，Installed-Size 26897，Depends **19 项**；
- `dpkg-shlibdeps` 正常执行（`logs/package-deps.log` 显示 `# exit: 0`，无 fallback）；
- 安装验证：`dpkg -i` 成功，版本 `KeePassXC 2.7.4-snapshot`，`desktop_ok=true`，`ldd_missing=[]`；
- 软件画像：`completeness_v2` 核心 **10/10** + GUI **5/5**（共 15/15）；
- 适配报告：8 章齐全；
- 决策日志：6 条（5 条 bootstrap 装包 + 1 条 install_deb），`result` 全部为 `ok`；
- 模型：`ADAPT_LLM=off`，0 次调用；无 `escalate.json`。

## 与 2026-12-14 发布轮的差异

- manifest 哈希：`e9b0b14551f34b4573a3f75db6a507cbda7314cedd187cb542cf824203b83f76`
  （本次 bootstrap 未传 `--archive`；补上 archive 字段后与 12-14 的 `38f355ea…` 等价）；
- `.deb` 体积：4,781,800 B vs 12-14 的 4,782,948 B（包内构建时间戳等非字节级差异，ADR-0006）；
- Depends 19 项、Installed-Size 26897、画像 15/15 与 12-14 发布轮一致。

## 原始证据字段

- `bootstrap/bootstrap.json`：`tool_version=0.4.0`、`ready=True`、`failures=[]`、`install_performed=True`；
- `bootstrap/env-manifest.json`：`source.root=/data/work/baseline/keepassxc-2.7.4`、`build_system=cmake`；
- `full/verify.json`：`deb_readable=true`、`install_ok=true`、`desktop_ok=true`、`ldd_missing=[]`；
- `full/software-profile.json`：`kind=gui`、`completeness_v2.passed=15/15`；
- `full/logs/package-deps.log`：`dpkg-shlibdeps` 退出码 0，无 fallback。
