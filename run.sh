#!/usr/bin/env bash
# 一键入口：依赖分析（默认）+ 可选 configure + 复赛全链路 adapt。
#
# 用法：
#   bash run.sh --src ~/work/baseline/keepassxc-2.7.4 --out artifacts/keepassxc
#   bash run.sh --src <源码目录> --out <产物目录> --configure
#   bash run.sh --src <源码目录> --out <产物目录> --adapt --yes
#   bash run.sh --src <源码目录> --env snapshot.json --kb demo-kb.json
#
# 默认只读分析，不安装任何软件包；--configure 只做配置，不进入编译。
# --adapt 会安装依赖、完整编译、打 .deb、生成软件画像与适配报告。
# 退出码：0 成功；1 阶段失败；2 参数错误；3 工具缺失。
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"

usage() {
  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
}

SRC=""
OUT=""
ENV_SNAP=""
KB=""
CONFIGURE=0
ADAPT=0
FEATURE_MODE="auto"
JOBS=2
INSTALL_DEPS=1
DRY_RUN=0
FRESH=0
INSTALL_DEB=0
VERIFY=1
EXTRA_PKGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --src)       SRC="${2:?--src 需要参数}"; shift 2 ;;
    --out)       OUT="${2:?--out 需要参数}"; shift 2 ;;
    --env)       ENV_SNAP="${2:?--env 需要参数}"; shift 2 ;;
    --kb)        KB="${2:?--kb 需要参数}"; shift 2 ;;
    --configure) CONFIGURE=1; shift ;;
    --adapt)     ADAPT=1; shift ;;
    --yes)       shift ;;
    --feature-mode) FEATURE_MODE="${2:?--feature-mode 需要参数}"; shift 2 ;;
    --jobs)      JOBS="${2:?--jobs 需要参数}"; shift 2 ;;
    --no-install-deps) INSTALL_DEPS=0; shift ;;
    --dry-run)   DRY_RUN=1; shift ;;
    --fresh)     FRESH=1; shift ;;
    --install-deb) INSTALL_DEB=1; shift ;;
    --no-verify) VERIFY=0; shift ;;
    --extra-package) EXTRA_PKGS+=("${2:?--extra-package 需要参数}"); shift 2 ;;
    --configure-timeout) CONFIGURE_TIMEOUT="${2:?需要参数}"; shift 2 ;;
    --build-timeout) BUILD_TIMEOUT="${2:?需要参数}"; shift 2 ;;
    --max-repairs) MAX_REPAIRS="${2:?需要参数}"; shift 2 ;;
    -h|--help)   usage; exit 0 ;;
    *) echo "未知参数: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$SRC" ]; then
  echo "缺少 --src" >&2; usage >&2; exit 2
fi
if [ ! -d "$SRC" ]; then
  echo "源码目录不存在: $SRC" >&2; exit 2
fi

SRC="$(cd "$SRC" && pwd)"
if [ -z "$OUT" ]; then
  OUT="$ROOT/artifacts/run-$(date +%Y%m%d-%H%M%S)"
fi
mkdir -p "$OUT/logs"

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

if [ "$ADAPT" = 1 ]; then
  echo "==> 复赛全链路 adapt（特性模式=$FEATURE_MODE，并行=$JOBS）"
  ARGS=(adapt --src "$SRC" --out "$OUT" --feature-mode "$FEATURE_MODE" --jobs "$JOBS")
  [ "$INSTALL_DEPS" = 0 ] && ARGS+=(--no-install-deps)
  [ "$DRY_RUN" = 1 ] && ARGS+=(--dry-run)
  [ "$FRESH" = 1 ] && ARGS+=(--fresh)
  [ "$INSTALL_DEB" = 1 ] && ARGS+=(--install-deb)
  [ "$VERIFY" = 0 ] && ARGS+=(--no-verify)
  [ -n "$ENV_SNAP" ] && ARGS+=(--env "$ENV_SNAP")
  [ -n "$KB" ] && ARGS+=(--kb "$KB")
  [ -n "${CONFIGURE_TIMEOUT:-}" ] && ARGS+=(--configure-timeout "$CONFIGURE_TIMEOUT")
  [ -n "${BUILD_TIMEOUT:-}" ] && ARGS+=(--build-timeout "$BUILD_TIMEOUT")
  [ -n "${MAX_REPAIRS:-}" ] && ARGS+=(--max-repairs "$MAX_REPAIRS")
  if [ ${#EXTRA_PKGS[@]} -gt 0 ]; then
    for pkg in "${EXTRA_PKGS[@]}"; do ARGS+=(--extra-package "$pkg"); done
  fi
  set +e
  "$PYTHON" -m adapt_agent.cli "${ARGS[@]}" 2>&1 | tee "$OUT/logs/adapt.log"
  RC=${PIPESTATUS[0]}
  set -e
  exit "$RC"
fi

echo "==> [1/3] 依赖分析"
ARGS=(analyze --src "$SRC" --out "$OUT")
[ -n "$ENV_SNAP" ] && ARGS+=(--env "$ENV_SNAP")
[ -n "$KB" ] && ARGS+=(--kb "$KB")
"$PYTHON" -m adapt_agent.cli "${ARGS[@]}" 2>&1 | tee "$OUT/logs/analyze.log"

echo "==> [2/3] 环境指纹"
{
  date -Is
  cat /etc/kylin-release 2>/dev/null || head -1 /etc/os-release 2>/dev/null || true
  uname -r
  uname -m
  gcc -dumpfullversion 2>/dev/null || true
  cmake --version 2>/dev/null | head -1 || true
  ninja --version 2>/dev/null || true
  pkg-config --modversion Qt5Core 2>/dev/null || true
} | tee "$OUT/env-fingerprint.txt"

CFG_EXIT=0
if [ "$CONFIGURE" = 1 ]; then
  echo "==> [3/3] configure（只配置，不编译）"
  if ! command -v cmake >/dev/null 2>&1; then
    echo "cmake 不存在，无法 configure" >&2
    exit 3
  fi
  set +e
  cmake -S "$SRC" -B "$OUT/build" -G Ninja -DWITH_XC_DOCS=OFF \
    2>&1 | tee "$OUT/logs/configure.log"
  CFG_EXIT=${PIPESTATUS[0]}
  set -e
  echo "$CFG_EXIT" > "$OUT/configure.exit"
  echo "configure EXIT=$CFG_EXIT（日志: $OUT/logs/configure.log）"
else
  echo "==> [3/3] 跳过 configure（需要时加 --configure）"
fi

echo "==> 结果"
"$PYTHON" - "$OUT" <<'PY'
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
summary = json.loads((out / "deps-diff.json").read_text(encoding="utf-8"))["summary"]
log = out / "decision-log.jsonl"
count = sum(1 for line in log.read_text(encoding="utf-8").splitlines() if line.strip())
print("阻塞=%d 未知=%d 可选=%d" % (summary["blocking"], summary["unknown"], summary["optional"]))
print("决策五元组=%d 条（result=pending）" % count)
print("报告=%s" % (out / "report.md").resolve())
print("产物目录=%s" % out.resolve())
PY

if [ "$CFG_EXIT" -ne 0 ]; then
  echo "configure 失败，退出码 $CFG_EXIT；看 $OUT/logs/configure.log" >&2
  exit 1
fi
exit 0
