# 2026-12-08 pre-bootstrap 证据

这一轮跑在 `bootstrap` 门禁上线之前，保留它是为了回溯：

- 证明 minimal/full 的编译、打包、画像链路在旧快照上已经跑通；
- 记录修复前的真实缺口（minimal `runtime.deps` 14/15；full appdata 解析失败 13/15）。

**它不是 M1 的最终验收证据。** 最终验收必须来自一次完整的 `10-clean` + `bootstrap` 轮次，
画像 15/15、安装冒烟通过、报告 8 章。新证据放到 `docs/runs/<run-id>/`。

| 模式 | 结果 | 说明 |
|---|---|---|
| min | `status=ok`，3.88 MB，56 项，14/15 | 缺 `runtime.deps`，已补 readelf 回退 |
| full | `status=ok`，4.78 MB，58 项，13/15 | appdata 畸形导致 license/homepage 缺失，已补正则回退 |

## 新 manifest 在真实源码上的审计结果（宿主机预演）

`build_manifest(sources/keepassxc-2.7.4.tar.gz 解压后的源码)`：

- 声明依赖 12 个：`Botan2`、`Minizip`、`OpenMP`、`PCSC`、`PkgConfig`、`QREncode`、`Qt5`、`Qt5X11Extras`、`Readline`、`X11`、`ZLIB`、`argon2`；
- 隐藏依赖 10 个：`libargon2-dev`、`libminizip-dev`、`libpcsclite-dev`、`libqrencode-dev`、`libreadline-dev`、
  `libusb-1.0-0-dev`、`libx11-dev`、`libxtst-dev`、`qtbase5-private-dev`、`zlib1g-dev`；
- minimal 计划 16 个包；full 计划 25 个包；
- full 比 minimal 多：`libminizip-dev`、`libpcsclite-dev`、`libqt5x11extras5-dev`、`libreadline-dev`、
  `libusb-1.0-0-dev`、`libx11-dev`、`libxi-dev`、`libxtst-dev`、`qtbase5-private-dev`。

这证明 `libusb` 与 Qt 私有头在**构建前**就被识别，不再依赖编译报错。

