#!/usr/bin/env bash
# 在 VM 上跑 M2 三个受控场景。
#
# 前置：
#   - 已跑过 bootstrap；
#   - ADAPT_LLM=on 且 ADAPT_LLM_API_KEY 已设置；
#   - 当前目录是 adapt-tools（run.sh 所在目录）。
#
# 用法：
#   bash scripts/run_m2_scenarios.sh          # 全部
#   bash scripts/run_m2_scenarios.sh c        # 只跑 C
#   SRC=/data/work/baseline/keepassxc-2.7.4 OUTROOT=/data/work/adapt/m2-scenarios bash scripts/run_m2_scenarios.sh
set -Eeuo pipefail

CASE="${1:-all}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SRC="${SRC:-/data/work/baseline/keepassxc-2.7.4}"
OUTROOT="${OUTROOT:-/data/work/adapt/m2-scenarios}"
MANIFEST="${MANIFEST:-/data/work/adapt/bootstrap/env-manifest.json}"
mkdir -p "$OUTROOT"

if [ "${ADAPT_LLM:-off}" != "on" ] || [ -z "${ADAPT_LLM_API_KEY:-}" ]; then
  echo "必须先设置 ADAPT_LLM=on 和 ADAPT_LLM_API_KEY" >&2
  exit 2
fi

PYTHON="${PYTHON:-python3}"

echo "==> LLM 自检"
if ! "$PYTHON" scripts/check_llm.py; then
  echo "LLM 自检失败：检查 key、base_url、model 是否正确" >&2
  exit 2
fi

SUMMARY="$OUTROOT/summary.md"
: > "$SUMMARY"
echo "# M2 受控场景（$(date -Is)）" >> "$SUMMARY"

run_case() {
  local name="$1"
  shift
  echo "==> $name"
  echo "## $name" >> "$SUMMARY"
  rm -rf "$OUTROOT/$name"
  set +e
  "$@" 2>&1 | tee "$OUTROOT/$name.log"
  local rc=${PIPESTATUS[0]}
  set -e
  echo "exit=$rc" >> "$SUMMARY"
  if [ -f "$OUTROOT/$name/state.json" ]; then
    "$PYTHON" scripts/summarize_run.py "$OUTROOT/$name" | tee -a "$SUMMARY"
    "$PYTHON" scripts/check_llm_audit.py "$OUTROOT/$name" | tee -a "$SUMMARY" || true
  fi
  echo "" >> "$SUMMARY"
}

# A. 缺 Qt5：--env 回放，只跑分析 + 计划，不编译
if [ "$CASE" = "all" ] || [ "$CASE" = "a" ]; then
  "$PYTHON" scripts/make_scenario_env.py \
    --name missing-qt5 --drop qtbase5-dev \
    --out "$OUTROOT/env-missing-qt5.json"

  run_case a-plan-llm \
    bash run.sh --src "$SRC" --out "$OUTROOT/a-plan-llm" \
    --adapt --yes --dry-run --feature-mode auto \
    --env "$OUTROOT/env-missing-qt5.json" --manifest "$MANIFEST"
fi

# B. KeeShare + minizip：移除开发包，install 阶段跳过它，强制 LLM 诊断
if [ "$CASE" = "all" ] || [ "$CASE" = "b" ]; then
  if dpkg -s libminizip-dev >/dev/null 2>&1; then
    echo "==> 移除 libminizip-dev（场景 B）"
    sudo apt-get remove -y libminizip-dev
  fi

  run_case b-minizip-diagnose \
    bash run.sh --src "$SRC" --out "$OUTROOT/b-minizip-diagnose" \
    --adapt --yes --feature-mode full --jobs 2 --fresh --install-deb \
    --skip-package libminizip-dev --no-rule-repair --allow-unverified --manifest "$MANIFEST"
fi

# C. Coverage + gcovr：注入 WITH_COVERAGE=ON，禁用确定性修复，强制 LLM 诊断
if [ "$CASE" = "all" ] || [ "$CASE" = "c" ]; then
  run_case c-coverage-diagnose \
    bash run.sh --src "$SRC" --out "$OUTROOT/c-coverage-diagnose" \
    --adapt --yes --feature-mode full --jobs 2 --fresh --install-deb \
    --extra-cmake-arg "-DWITH_COVERAGE=ON" --no-rule-repair --manifest "$MANIFEST"
fi

echo "完成。汇总：$SUMMARY"
