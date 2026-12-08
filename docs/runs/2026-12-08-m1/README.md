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
| `keepassxc --version` | `KeePassXC 2.7.4-snapshot` | **待重跑验证**（GUI 版启动被 FDO/DBus 卡住） |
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

## 唯一未闭环项

full 的 `verify.json` 里 `version_output` 为空。原因是 GUI 版 `keepassxc --version` 在
`Application` 构造阶段被 FDO/DBus 初始化卡住，20 s 超时；安装本身成功，`ldd_missing=[]`。

工具已修：

- 超时也保留已输出的 stdout/stderr；
- GUI 版失败时回退同目录 `keepassxc-cli --version`；
- 新增 `bash run.sh verify --out ...`，只重跑验证和报告，不重新编译。

重跑命令：

```bash
cd ~/work/adapt-tools
bash run.sh verify --out /data/work/adapt/full

python3 -c "import json;d=json.load(open('/data/work/adapt/full/verify.json'));print(d.get('version_output'));print(d.get('version_error',''))"
```

期望 `version_output` 非空（`KeePassXC ...` 或 `2.7.4`）。把新的 `verify.json` 和
`report.md` 覆盖回本目录后，M1 即闭环。
