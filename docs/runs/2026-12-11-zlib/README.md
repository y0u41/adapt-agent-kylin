# 2026-12-11 zlib 1.3.1（CMake，第五个项目）

## 结论

| 项 | 结果 |
|---|---|
| 源码 | zlib 1.3.1 |
| 构建系统 | CMake（源码同时带 configure，按优先级走 CMake） |
| `state.status` | `ok` |
| `.deb` | `zlib_1.3.1-1kylin1_amd64.deb`（97604 B） |
| 安装 | `install_ok=True` |
| 画像 | 核心 8/9，GUI 不适用 |
| 报告 | 8 章 |

## 安装路径修正

zlib 的 `CMakeLists.txt` 把 `${CMAKE_INSTALL_PREFIX}` 烘进绝对 `DESTINATION`
（`INSTALL_LIB_DIR` 等缓存变量），只在 `cmake --install --prefix /usr` 改不回来。
现在 configure 阶段就传 `-DCMAKE_INSTALL_PREFIX=/usr`。

## 文件冲突处理

暂存树中的 `/usr/include/zconf.h` 等文件属于系统包 `zlib1g-dev`，`dpkg -i` 默认拒绝覆盖。
工具扫描 `dpkg-query -S` 得出归属，并在 control 中声明：

```text
Replaces: zlib1g-dev
```

`decision-log.jsonl` 中有对应的 `declare_replaces` 五元组记录，未使用 `--force-overwrite`。

## 文件

```text
state.json
verify.json
software-profile.json
report.md
decision-log.jsonl
logs/*.log
```
