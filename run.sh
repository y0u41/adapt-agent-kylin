#!/usr/bin/env bash
# 一键入口：bootstrap 门禁 + 依赖分析（默认）+ 复赛全链路 adapt。
#
# 用法：
#   bash run.sh bootstrap --src <源码目录> --out /data/work/adapt/bootstrap
#   bash run.sh verify-env --manifest /data/work/adapt/bootstrap/env-manifest.json --profile full
#   bash run.sh verify --out /data/work/adapt/full
#   bash run.sh --version                     # 查看当前包版本与已注册构建系统
#   bash run.sh --src <源码目录> --out <产物目录> --adapt --yes
#   bash run.sh all --src <源码目录> --out <产物目录> --yes   # 一条命令：bootstrap + adapt
#   bash run.sh --src <源码目录> --out <产物目录> --configure
#   bash run.sh --src <源码目录> --out <产物目录> --adapt --dry-run
#
# adapt 默认要求 bootstrap 通过（<out>/../bootstrap/env-manifest.json）；
# 调试时可加 --allow-unverified 跳过门禁。
# 退出码：0 成功；1 阶段失败；2 参数错误；3 工具缺失。
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"

# 兼容两种布局：
#   仓库内：  <root>/src/adapt_agent
#   解包后：  <root>/adapt_agent（bundle 把包放在根目录）
if [ -d "$ROOT/src/adapt_agent" ]; then
  AGENT_HOME="$ROOT/src"
elif [ -d "$ROOT/adapt_agent" ]; then
  AGENT_HOME="$ROOT"
else
  echo "找不到 adapt_agent 包：$ROOT/src 或 $ROOT/adapt_agent" >&2
  exit 3
fi
export PYTHONPATH="$AGENT_HOME${PYTHONPATH:+:$PYTHONPATH}"

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
}

# bootstrap / verify-env / verify 直接转发给 Python CLI，参数由 argparse 校验。
case "${1:-}" in
  version|--version|-v)
    if ! "$PYTHON" -m adapt_agent.cli version; then
      echo "（adapt_agent 读取失败，以下仅显示包内 BUILD-INFO）" >&2
    fi
    if [ -f "$ROOT/BUILD-INFO" ]; then
      echo "---- BUILD-INFO ----"
      sed 's/^/  /' "$ROOT/BUILD-INFO"
    else
      echo "（仓库内运行：无 BUILD-INFO，版本以 git 提交为准）"
    fi
    exit 0
    ;;
  bootstrap|verify-env|verify)
    CMD="$1"
    shift
    exec "$PYTHON" -m adapt_agent.cli "$CMD" "$@"
    ;;
  all)
    shift
    set -- --all "$@"
    ;;
esac

SRC=""
OUT=""
ENV_SNAP=""
KB=""
CONFIGURE=0
ADAPT=0
ALL=0
PROFILE="full"
FEATURE_MODE="auto"
JOBS=2
INSTALL_DEPS=1
DRY_RUN=0
FRESH=0
INSTALL_DEB=0
VERIFY=1
ALLOW_UNVERIFIED=0
MANIFEST=""
EXTRA_CMAKE_ARGS=()
SKIP_PACKAGES=()
NO_RULE_REPAIR=0
EXTRA_PKGS=()
ENGINE="next"

while [ $# -gt 0 ]; do
  case "$1" in
    --src)       SRC="${2:?--src 需要参数}"; shift 2 ;;
    --out)       OUT="${2:?--out 需要参数}"; shift 2 ;;
    --env)       ENV_SNAP="${2:?--env 需要参数}"; shift 2 ;;
    --kb)        KB="${2:?--kb 需要参数}"; shift 2 ;;
    --configure) CONFIGURE=1; shift ;;
    --adapt)     ADAPT=1; shift ;;
    --all)       ALL=1; shift ;;
    --profile)   PROFILE="${2:?--profile 需要参数}"; shift 2 ;;
    --profile=*) PROFILE="${1#*=}"; shift ;;
    --yes)       shift ;;
    --feature-mode) FEATURE_MODE="${2:?--feature-mode 需要参数}"; shift 2 ;;
    --feature-mode=*) FEATURE_MODE="${1#*=}"; shift ;;
    --jobs)      JOBS="${2:?--jobs 需要参数}"; shift 2 ;;
    --jobs=*)    JOBS="${1#*=}"; shift ;;
    --no-install-deps) INSTALL_DEPS=0; shift ;;
    --dry-run)   DRY_RUN=1; shift ;;
    --fresh)     FRESH=1; shift ;;
    --install-deb) INSTALL_DEB=1; shift ;;
    --no-verify) VERIFY=0; shift ;;
    --manifest)  MANIFEST="${2:?--manifest 需要参数}"; shift 2 ;;
    --allow-unverified) ALLOW_UNVERIFIED=1; shift ;;
    --extra-cmake-arg) EXTRA_CMAKE_ARGS+=("${2:?--extra-cmake-arg 需要参数}"); shift 2 ;;
    --extra-cmake-arg=*) EXTRA_CMAKE_ARGS+=("${1#*=}"); shift ;;
    --skip-package) SKIP_PACKAGES+=("${2:?--skip-package 需要参数}"); shift 2 ;;
    --skip-package=*) SKIP_PACKAGES+=("${1#*=}"); shift ;;
    --no-rule-repair) NO_RULE_REPAIR=1; shift ;;
    --extra-package) EXTRA_PKGS+=("${2:?--extra-package 需要参数}"); shift 2 ;;
    --configure-timeout) CONFIGURE_TIMEOUT="${2:?需要参数}"; shift 2 ;;
    --build-timeout) BUILD_TIMEOUT="${2:?需要参数}"; shift 2 ;;
    --max-repairs) MAX_REPAIRS="${2:?需要参数}"; shift 2 ;;
    --engine)    ENGINE="${2:?--engine 需要参数}"; shift 2 ;;
    --engine=*)  ENGINE="${1#*=}"; shift ;;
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

if [ "$ALL" = 1 ]; then
  ADAPT=1
  BOOT_DIR="$OUT/bootstrap"
  echo "==> [1/2] bootstrap（profile=$PROFILE）"
  bash "$0" bootstrap --src "$SRC" --out "$BOOT_DIR" --profile "$PROFILE"
  MANIFEST="$BOOT_DIR/env-manifest.json"
  echo "==> [2/2] adapt（manifest=$MANIFEST）"
fi

if [ "$ADAPT" = 1 ]; then
  echo "==> 复赛全链路 adapt（特性模式=$FEATURE_MODE，并行=$JOBS）"
  ARGS=(adapt --src "$SRC" --out "$OUT" --feature-mode "$FEATURE_MODE" --jobs "$JOBS" --engine "$ENGINE")
  [ "$INSTALL_DEPS" = 0 ] && ARGS+=(--no-install-deps)
  [ "$DRY_RUN" = 1 ] && ARGS+=(--dry-run)
  [ "$FRESH" = 1 ] && ARGS+=(--fresh)
  [ "$INSTALL_DEB" = 1 ] && ARGS+=(--install-deb)
  [ "$VERIFY" = 0 ] && ARGS+=(--no-verify)
  [ -n "$MANIFEST" ] && ARGS+=(--manifest "$MANIFEST")
  [ "$ALLOW_UNVERIFIED" = 1 ] && ARGS+=(--allow-unverified)
  [ "$NO_RULE_REPAIR" = 1 ] && ARGS+=(--no-rule-repair)
  if [ ${#EXTRA_CMAKE_ARGS[@]} -gt 0 ]; then
    for arg in "${EXTRA_CMAKE_ARGS[@]}"; do ARGS+=("--extra-cmake-arg=$arg"); done
  fi
  if [ ${#SKIP_PACKAGES[@]} -gt 0 ]; then
    for pkg in "${SKIP_PACKAGES[@]}"; do ARGS+=(--skip-package "$pkg"); done
  fi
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
"$PYTHON" "$ROOT/scripts/summarize_analysis.py" "$OUT"

if [ "$CFG_EXIT" -ne 0 ]; then
  echo "configure 失败，退出码 $CFG_EXIT；看 $OUT/logs/configure.log" >&2
  exit 1
fi
exit 0
