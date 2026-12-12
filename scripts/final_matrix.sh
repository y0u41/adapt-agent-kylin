#!/usr/bin/env bash
# 发布轮：在干净快照上依次跑五个项目，产出可归档的证据。
#
# 用法：
#   bash scripts/final_matrix.sh                 # 默认 /data/work/baseline 与 /data/work/adapt/release
#   bash scripts/final_matrix.sh --jobs 2 --baseline /data/work/baseline --work /data/work/adapt/release
#
# 前置：
#   - 已还原基线快照（如 10-clean）
#   - 免密 sudo：sudo -n true
#   - 工具已解压到任意目录，从该目录执行本脚本
#   - 源码已解压到 $BASELINE/{keepassxc-2.7.4,jq-1.7.1,libmpdclient-2.20,lz4-1.9.4,zlib-1.3.1}
#
# 产物：
#   $WORK/<name>/{state.json,report.md,...}
#   $WORK/bootstrap-<name>/{bootstrap.json,env-manifest.json,...}
#   $WORK/release-summary.md
#   ~/桌面/release-evidence.tar.gz（只含 JSON/报告/日志，不含 build/stage/dist）
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASELINE="/data/work/baseline"
WORK="/data/work/adapt/release"
JOBS=2
FEATURE="full"

while [ $# -gt 0 ]; do
  case "$1" in
    --baseline) BASELINE="${2:?--baseline 需要参数}"; shift 2 ;;
    --work)     WORK="${2:?--work 需要参数}"; shift 2 ;;
    --jobs)     JOBS="${2:?--jobs 需要参数}"; shift 2 ;;
    --feature-mode) FEATURE="${2:?--feature-mode 需要参数}"; shift 2 ;;
    -h|--help)  sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "未知参数: $1" >&2; exit 2 ;;
  esac
done

PROJECTS=(
  "kpxc:keepassxc-2.7.4"
  "jq:jq-1.7.1"
  "mpd:libmpdclient-2.20"
  "lz4:lz4-1.9.4"
  "zlib:zlib-1.3.1"
)

command -v sudo >/dev/null 2>&1 || { echo "缺少 sudo" >&2; exit 3; }
sudo -n true 2>/dev/null || {
  echo "sudo 未配置免密：echo \"$USER ALL=(ALL) NOPASSWD:ALL\" | sudo tee /etc/sudoers.d/$USER-nopasswd" >&2
  exit 3
}

# Autotools（jq）需要 libtool，KYSEC 严格模式会拦截
if command -v getstatus >/dev/null 2>&1; then
  status_text="$(getstatus 2>/dev/null || true)"
  if echo "$status_text" | grep -q "KySec status: enabled" && ! echo "$status_text" | grep -qi softmode; then
    echo "==> KYSEC enabled，切换 softmode 以允许 libtool 子进程"
    sudo -n setstatus softmode || echo "警告：setstatus softmode 失败，Autotools 项目可能被拦截" >&2
  fi
fi

mkdir -p "$WORK"
SUMMARY="$WORK/release-summary.md"
{
  echo "# 发布轮矩阵结果（$(date -Is)）"
  echo
  echo "| 项目 | bootstrap | adapt | .deb | 画像 |"
  echo "|---|---|---|---|---|"
} > "$SUMMARY"

FAILED=0
for entry in "${PROJECTS[@]}"; do
  name="${entry%%:*}"
  src="$BASELINE/${entry##*:}"
  out="$WORK/$name"
  boot="$WORK/bootstrap-$name"

  echo
  echo "==================== $name ===================="
  if [ ! -d "$src" ]; then
    echo "跳过：源码目录不存在 $src"
    echo "| $name | 缺失 | - | - | - |" >> "$SUMMARY"
    FAILED=1
    continue
  fi

  rm -rf "$boot" "$out"
  archive="$BASELINE/${entry##*:}.tar.gz"
  if [ -f "$archive" ]; then
    bash "$ROOT/run.sh" bootstrap --src "$src" --out "$boot" --profile full --archive "$archive"
  else
    bash "$ROOT/run.sh" bootstrap --src "$src" --out "$boot" --profile full
  fi
  boot_rc=$?

  bash "$ROOT/run.sh" --src "$src" --out "$out" --adapt --yes \
    --feature-mode "$FEATURE" --jobs "$JOBS" --fresh --install-deb \
    --manifest "$boot/env-manifest.json"
  adapt_rc=$?

  python3 - "$boot" "$out" "$name" "$SUMMARY" "$boot_rc" "$adapt_rc" <<'PY'
import json, sys
from pathlib import Path

boot_dir, out_dir, name, summary, boot_rc, adapt_rc = sys.argv[1:7]
boot = {}
state = {}
profile = {}
for path, target in ((Path(boot_dir) / "bootstrap.json", boot), (Path(out_dir) / "state.json", state),
                     (Path(out_dir) / "software-profile.json", profile)):
    if path.exists():
        try:
            target.update(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass

deb = state.get("deb", {})
comp = profile.get("completeness_v2", {})
core = comp.get("core", {})
gui = comp.get("gui", {})
profile_text = "-"
if core:
    profile_text = "核心 %s/%s" % (core.get("passed", 0), core.get("total", 0))
    if gui.get("applicable"):
        profile_text += " + GUI %s/%s" % (gui.get("passed", 0), gui.get("total", 0))
row = "| %s | %s | %s | %s | %s | %s |" % (
    name,
    "ok" if boot.get("ready") else "fail(%s)" % boot_rc,
    state.get("status", "missing"),
    Path(deb.get("path", "")).name or "-",
    profile_text,
)
with open(summary, "a", encoding="utf-8") as fh:
    fh.write(row + "\n")
PY

  if [ "$boot_rc" -ne 0 ] || [ "$adapt_rc" -ne 0 ]; then
    FAILED=1
    echo "!! $name 失败：bootstrap=$boot_rc adapt=$adapt_rc"
    [ -f "$out/escalate.json" ] && echo "   escalate: $out/escalate.json"
  fi
done

echo
echo "汇总：$SUMMARY"
sed -n '1,20p' "$SUMMARY"

EVIDENCE="$HOME/桌面/release-evidence.tar.gz"
[ -d "$HOME/桌面" ] || EVIDENCE="$HOME/release-evidence.tar.gz"
FILES=()
for entry in "${PROJECTS[@]}"; do
  name="${entry%%:*}"
  for rel in "$name/state.json" "$name/plan.json" "$name/verify.json" \
             "$name/software-profile.json" "$name/report.md" "$name/metrics.json" \
             "$name/engine.json" "$name/decision-log.jsonl"; do
    [ -f "$WORK/$rel" ] && FILES+=("$rel")
  done
  if [ -d "$WORK/$name/logs" ]; then
    for log in "$WORK/$name/logs/"*.log; do
      [ -f "$log" ] && FILES+=("$name/logs/$(basename "$log")")
    done
  fi
  for rel in "bootstrap-$name/bootstrap.json" "bootstrap-$name/env-manifest.json" \
             "bootstrap-$name/env-report.md"; do
    [ -f "$WORK/$rel" ] && FILES+=("$rel")
  done
done
[ -f "$WORK/release-summary.md" ] && FILES+=("release-summary.md")

if [ ${#FILES[@]} -gt 0 ]; then
  tar czf "$EVIDENCE" -C "$WORK" "${FILES[@]}"
  echo "证据包：$EVIDENCE（$(du -h "$EVIDENCE" | cut -f1)）"
fi

if [ "$FAILED" -ne 0 ]; then
  echo "有项目失败；先看各目录的 escalate.json 与 logs/。" >&2
  exit 1
fi
echo "全部项目通过。"
