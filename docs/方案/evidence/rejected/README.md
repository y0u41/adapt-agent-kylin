# 不可用截图

这些截图**不能**作为文档中的证据使用，保留是为了说明采集时踩到的坑。

| 文件 | 问题 | 正确做法 |
|---|---|---|
| `E-03-wrong-cwd.png` | 12-04：在 `~/桌面` 执行 cmake，报 `source directory ... does not appear to contain CMakeLists.txt`；不是 Qt5 缺失 | `cd ~/work/baseline/keepassxc-2.7.4` 后再执行，并先 `set -o pipefail` |
| `E-03-wrong-cwd-1205.png` | 12-05：回滚 `01b` 后源码目录不存在，`cd` 失败但仍停留在 `~/桌面`；错误同上 | 先 `cd ~/work/baseline && tar xf keepassxc-2.7.4.tar.gz`，确认 `pwd` 后再跑 |
