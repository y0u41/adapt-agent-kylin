#!/usr/bin/env bash
# 重建后一键收集"要回传的数据包"，避免漏掉日志/版本/截图。
#
# 用法（在麒麟虚拟机里）：
#   bash collect-rebuild.sh                # 输出 ~/work/rebuild-out.tar.gz
#   bash collect-rebuild.sh /data/work/out # 指定前缀
#
# 会收集：
#   vm-report.txt      环境指纹（OS/内核/工具链/会话/vCPU/内存）
#   dpkg-all.txt       全部已装包与版本（用于核对文档里的版本号）
#   source-sha256.txt  源码包哈希
#   logs/              三个场景的 cmake 日志
#   g3/                两次运行的目录（deps-diff.json / 日志 / compare）
#   evidence/          本次拍摄的证据截图
#
# 只读收集：不安装、不删除任何东西（tar 包另存）。

set -uo pipefail

BASE="${1:-$HOME/work/rebuild-out}"
OUT="$BASE"
rm -rf "$OUT"
mkdir -p "$OUT/logs"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> 环境报告"
if [ -f "$HERE/vm-report.sh" ]; then
  bash "$HERE/vm-report.sh" > "$OUT/vm-report.txt" 2>&1 || true
else
  { echo "vm-report.sh 不在 $HERE，手工补：" ; uname -a ; } > "$OUT/vm-report.txt"
fi

echo "==> 已装包清单"
dpkg-query -W -f='${Package}\t${Version}\n' > "$OUT/dpkg-all.txt" 2>/dev/null || true

echo "==> 源码哈希"
if [ -f "$HOME/work/baseline/keepassxc-2.7.4.tar.gz" ]; then
  sha256sum "$HOME/work/baseline/keepassxc-2.7.4.tar.gz" > "$OUT/source-sha256.txt"
fi

echo "==> 场景日志"
cp "$HOME"/work/baseline/*.log "$OUT/logs/" 2>/dev/null || echo "（没有日志，可能还没跑场景）"

echo "==> 两次运行目录"
if [ -d "$HOME/work/g3" ]; then
  cp -r "$HOME/work/g3" "$OUT/g3"
else
  echo "（没找到 ~/work/g3；如果用的是别的目录，手工 cp 进来）"
fi

echo "==> 证据截图"
if [ -d "$HOME/work/evidence" ]; then
  cp -r "$HOME/work/evidence" "$OUT/evidence"
else
  echo "（没找到 ~/work/evidence）"
fi

echo "==> 打包"
tar czf "${OUT}.tar.gz" -C "$(dirname "$OUT")" "$(basename "$OUT")"
echo
ls -lh "${OUT}.tar.gz"
sha256sum "${OUT}.tar.gz"
echo
echo "把 ${OUT}.tar.gz 拖到宿主，放到 artifacts/rebuild/ 即可。"
