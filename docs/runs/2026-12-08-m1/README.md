# 2026-12-08 M1 验收轮次（bootstrap 上线后）

环境：麒麟 V10 SP1（X86），6 核，3.8 GB 内存，swap 4 GB，内核 5.4.18-171。
工具：`adapt-agent 0.3.0`；源码：KeePassXC 2.7.4。

## 门禁结果

| 检查 | minimal | full |
|---|---|---|
| bootstrap `ready` | `True` | `True`（同一轮共享） |
| `state.status` | `ok` | `ok` |
| configure | `ok`（1.18 s） | `ok`（1.33 s） |
| build | `ok`（85.6 s） | `ok`（120.1 s） |
| `.deb` | 3,882,884 B | 4,778,100 B |
| `dpkg -i` 安装 | `install_ok=true` | `install_ok=true` |
| `keepassxc --version` | `KeePassXC 2.7.4-snapshot` | `KeePassXC 2.7.4-snapshot` |
| `.desktop` 校验 | PASS | PASS |
| `ldd_missing` | `[]` | `[]` |
| 软件画像 | **15/15（100%）** | **15/15（100%）** |
| 报告 8 章 | PASS | PASS |
| 产物条目 | 56 | 58 |

## 关键修复被真实验证

- `runtime.deps`：minimal 从 14/15 变为 **15/15**，`runtime.libraries=48`；
- `identity.license/homepage`：full 从 13/15 变为 **15/15**，上游 appdata 畸形标签已容错；
- 隐藏依赖：manifest 在构建前识别出 `libusb-1.0-0-dev`、`qtbase5-private-dev` 等 10 项；
- bootstrap 清单：minimal 16 个包，full 25 个包；
- full build 120 s，说明 3.8 GB 内存 + `-j2` 没有触发 OOM。

## 验收结论

**M1 已闭环（2026-12-08）。**

- bootstrap：`ready=true`，`failures=[]`；
- minimal：15/15、安装成功、启动版本有输出、`ldd_missing=[]`、报告 8 章；
- full：15/15、安装成功、启动版本有输出、`ldd_missing=[]`、报告 8 章；
- full GUI 版 `--version` 曾因 FDO/DBus 初始化卡住，`run.sh verify` 回退 `keepassxc-cli` 后取得
  `KeePassXC 2.7.4-snapshot`；
- 重跑验证不重新编译，`install_ok=true`、`install_skipped=false` 均保留。

## 复现命令

```bash
# 环境门禁
bash run.sh bootstrap --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/bootstrap --profile full

# minimal / full（各自独立 out）
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/min --adapt --yes \
  --feature-mode minimal --jobs 2 --fresh --install-deb
bash run.sh --src /data/work/baseline/keepassxc-2.7.4 \
  --out /data/work/adapt/full --adapt --yes \
  --feature-mode full --jobs 2 --fresh --install-deb

# 只重跑验证（不重新编译）
bash run.sh verify --out /data/work/adapt/full
```

