#!/usr/bin/env bash
# 快照切换后一键恢复工作目录（初赛 / 复赛通用）。
#
# 背景：VMware 快照会回滚整块磁盘，~/work 与 /data/work 里的东西都会消失。
# 解决办法：把素材放在“宿主侧”目录（共享文件夹、独立持久盘或桌面拖拽），
# 本脚本负责从这些位置把源码与工具恢复到 ~/work。
#
# 用法：
#   bash vm_restore_env.sh initial   # 初赛：g3-bundle.tar.gz，工具版本 0.2.0
#   bash vm_restore_env.sh final     # 复赛：adapt-bundle.tar.gz，工具版本 0.3.0
#
# 搜索顺序：共享文件夹 → /mnt/persist → 桌面 → /data/work/baseline
set -Eeuo pipefail

MODE="${1:-initial}"
WORK="$HOME/work"
BASELINE="$WORK/baseline"
TOOLS="$WORK/tools"

case "$MODE" in
  initial) BUNDLE_NAME="g3-bundle.tar.gz"; EXPECT="0.2.0" ;;
  final)   BUNDLE_NAME="adapt-bundle.tar.gz"; EXPECT="0.3.0" ;;
  *) echo "用法: $0 [initial|final]" >&2; exit 2 ;;
esac

search_dirs() {
  local dir
  for dir in /media/sf_* /mnt/hgfs/* /mnt/persist "$HOME/桌面" /data/work/baseline; do
    [ -d "$dir" ] && printf '%s\n' "$dir"
  done
}

find_asset() {
  local name="$1" dir
  while IFS= read -r dir; do
    if [ -f "$dir/$name" ]; then
      printf '%s\n' "$dir/$name"
      return 0
    fi
  done < <(search_dirs)
  return 1
}

SRC_TGZ=$(find_asset keepassxc-2.7.4.tar.gz || true)
BUNDLE=$(find_asset "$BUNDLE_NAME" || true)

if [ -z "$SRC_TGZ" ]; then
  echo "找不到 keepassxc-2.7.4.tar.gz（共享目录/持久盘/桌面都没有）" >&2
  exit 1
fi
if [ -z "$BUNDLE" ]; then
  echo "找不到 $BUNDLE_NAME（共享目录/持久盘/桌面都没有）" >&2
  exit 1
fi

mkdir -p "$BASELINE" "$TOOLS"

if [ ! -f "$BASELINE/keepassxc-2.7.4/CMakeLists.txt" ]; then
  echo "解压源码：$SRC_TGZ"
  tar xf "$SRC_TGZ" -C "$BASELINE"
fi

if [ ! -f "$TOOLS/adapt_agent/__init__.py" ]; then
  echo "解压工具：$BUNDLE"
  tar xzf "$BUNDLE" -C "$TOOLS"
fi

VERSION=$(cd "$TOOLS" && python3 -c "import adapt_agent; print(adapt_agent.__version__)")
echo "源码：$BASELINE/keepassxc-2.7.4"
echo "工具：$TOOLS（adapt_agent $VERSION）"

if [ "$VERSION" != "$EXPECT" ]; then
  echo "版本不符：期望 $EXPECT，实际 $VERSION" >&2
  exit 1
fi

if [ "$MODE" = "initial" ]; then
  dpkg -s qtbase5-dev >/dev/null 2>&1 && echo "Qt：已装" || echo "Qt：未装"
  dpkg -s libminizip-dev >/dev/null 2>&1 && echo "minizip：已装" || echo "minizip：未装"
  command -v gcovr >/dev/null 2>&1 && echo "gcovr：已装" || echo "gcovr：未装"
fi

echo "恢复完成"
