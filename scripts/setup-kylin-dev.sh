#!/usr/bin/env bash
# 银河麒麟 V10 SP1 (X86_64) 开发环境初始化
#
# 用法：
#   ./setup-kylin-dev.sh --toolchain  只装工具链（场景 A 用；不装任何开发库）
#   ./setup-kylin-dev.sh --core       工具链 + 核心依赖（场景 B/C 用；不含 minizip）
#   ./setup-kylin-dev.sh              默认 = --full（core + minizip + GUI 自动化 + Python）
#   ./setup-kylin-dev.sh --optional   追加可选特性依赖（YubiKey / 浏览器集成）
#
# 设计依据见 docs/plans/初赛计划.md 第 4 节（快照阶梯）与 ADR-0008。
# 刻意不安装：gcovr（场景 C 需要它缺失）、asciidoctor（保留 20 秒 E3 证据）、quazip（2.7.4 不使用）。

set -uo pipefail

MODE="full"
WITH_OPTIONAL=0
for arg in "$@"; do
  case "$arg" in
    --toolchain) MODE="toolchain" ;;
    --core) MODE="core" ;;
    --full) MODE="full" ;;
    --optional) WITH_OPTIONAL=1 ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "未知参数: $arg"; exit 2 ;;
  esac
done

SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi

install_group() {
  local name="$1"; shift
  echo
  echo "=================================================================="
  echo ">> 安装组：${name}"
  echo "=================================================================="
  # shellcheck disable=SC2086
  $SUDO apt-get install -y --no-install-recommends "$@" \
    && echo "[OK] ${name}" \
    || echo "[FAIL] ${name} —— 记录缺失包名后继续，稍后单独补装"
}

echo "==> 模式: ${MODE}$([ "$WITH_OPTIONAL" -eq 1 ] && echo ' + optional')"
echo "==> 更新软件源索引"
$SUDO apt-get update || echo "[WARN] apt update 失败，检查 /etc/apt/sources.list"

install_group "基础工具链" \
  build-essential cmake ninja-build git pkg-config ccache \
  patchelf dpkg-dev fakeroot openssh-server file unzip zip curl wget \
  vim tmux htop tree jq ripgrep

# 默认构建必需项。注意：不含 minizip —— 场景 B 依赖它缺失。
if [ "$MODE" != "toolchain" ]; then
  install_group "KeePassXC 核心依赖" \
    qtbase5-dev qttools5-dev qttools5-dev-tools libqt5svg5-dev libqt5x11extras5-dev \
    libbotan-2-dev libargon2-dev zlib1g-dev libqrencode-dev \
    libxi-dev libxtst-dev
else
  echo
  echo ">> --toolchain：跳过核心依赖（场景 A 需要 Qt5 缺失，这是刻意的）"
fi

if [ "$WITH_OPTIONAL" -eq 1 ]; then
  install_group "可选特性依赖（YubiKey / 浏览器集成 / CLI readline）" \
    libpcsclite-dev libyubikey-dev libykpers-1-dev libmicrohttpd-dev libreadline-dev
fi

if [ "$MODE" = "full" ]; then
  # KeeShare 需要 minizip；装完才具备完整构建条件
  install_group "完整构建补充" \
    libminizip-dev

  install_group "GUI 自动化与无障碍" \
    xdotool wmctrl x11-utils x11-apps imagemagick scrot \
    at-spi2-core libatspi2.0-0 python3-pyatspi gir1.2-atspi-2.0 \
    python3-gi dbus-x11 xvfb python3-tk

  install_group "Python 运行时" \
    python3-venv python3-pip python3-dev python3-xlib

  echo
  echo "==> 创建 Python 虚拟环境"
  mkdir -p "$HOME/work"
  if [ ! -d "$HOME/work/.venv" ]; then
    python3 -m venv "$HOME/work/.venv"
  fi
  # shellcheck disable=SC1091
  source "$HOME/work/.venv/bin/activate"
  python -m pip install -U pip
  PIP_MIRROR="https://mirrors.aliyun.com/pypi/simple"
  pip install -i "$PIP_MIRROR" --trusted-host mirrors.aliyun.com \
              openai pyautogui pillow opencv-python numpy \
              pytest pyyaml jinja2 rich loguru python-dotenv \
    || pip install openai pyautogui pillow opencv-python numpy \
                   pytest pyyaml jinja2 rich loguru python-dotenv \
    || echo "[FAIL] pip 依赖安装失败；VM 访问外网受限时务必使用国内镜像"
fi

echo
echo "==> 关闭锁屏/屏保（GUI 自动化前置）"
gsettings set org.ukui.screensaver idle-activation-enabled false 2>/dev/null || true
gsettings set org.ukui.screensaver lock-enabled false 2>/dev/null || true
gsettings set org.ukui.power-manager sleep-computer-ac 0 2>/dev/null || true
xset s off 2>/dev/null || true
xset -dpms 2>/dev/null || true

echo
echo "==> 环境自检"
printf '%-22s %s\n' "OS:"      "$(cat /etc/kylin-release 2>/dev/null || echo unknown)"
printf '%-22s %s\n' "Arch:"    "$(uname -m)"
printf '%-22s %s\n' "Session:" "${XDG_SESSION_TYPE:-unknown}"
printf '%-22s %s\n' "GCC:"     "$(gcc -dumpversion 2>/dev/null || echo missing)"
printf '%-22s %s\n' "CMake:"   "$(cmake --version 2>/dev/null | head -1 || echo missing)"
printf '%-22s %s\n' "Qt5Core:" "$(pkg-config --modversion Qt5Core 2>/dev/null || echo missing)"
printf '%-22s %s\n' "minizip:" "$(dpkg-query -W -f='${Version}' libminizip-dev 2>/dev/null || echo missing)"
printf '%-22s %s\n' "gcovr:"   "$(command -v gcovr || echo 'absent (场景 C 预期)')"
printf '%-22s %s\n' "xdotool:" "$(command -v xdotool || echo missing)"
printf '%-22s %s\n' "at-spi:"  "$(python3 -c 'import pyatspi' 2>/dev/null && echo ok || echo missing)"

echo
echo "完成。下一步见 docs/Build.md 与 docs/plans/初赛计划.md。"
