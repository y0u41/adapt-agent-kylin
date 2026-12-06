#!/usr/bin/env bash
# 在麒麟虚拟机内运行，输出一份可直接粘贴回对话的环境报告。
# 用法：bash vm-report.sh

echo "===== VM REPORT BEGIN ====="
os_name="$(grep -m1 '^PRETTY_NAME=' /etc/os-release 2>/dev/null | cut -d= -f2- | tr -d '\"')"
[ -n "$os_name" ] || os_name="$(cat /etc/kylin-release 2>/dev/null || echo unknown)"
echo "os        : $os_name"
echo "arch      : $(uname -m)"
echo "kernel    : $(uname -r)"
echo "session   : ${XDG_SESSION_TYPE:-unknown}"
echo "desktop   : ${XDG_CURRENT_DESKTOP:-unknown}"
echo "cpu       : $(nproc) vCPU"
echo "mem       : $(LANG=C free -h | awk '/^Mem:/{print $2}')"
echo "disk_root : $(df -h / | awk 'NR==2{print $2" total, "$4" free"}')"
echo "disk_data : $(df -h /data 2>/dev/null | awk 'NR==2{print $2" total, "$4" free"}')"
echo "gcc       : $(gcc -dumpversion 2>/dev/null || echo missing)"
echo "cmake     : $(cmake --version 2>/dev/null | head -1 || echo missing)"
echo "ninja     : $(ninja --version 2>/dev/null || echo missing)"
echo "qt5       : $(pkg-config --modversion Qt5Core 2>/dev/null || echo missing)"
echo "xdotool   : $(command -v xdotool || echo missing)"
echo "atspi     : $(python3 -c 'import pyatspi' 2>/dev/null && echo ok || echo missing)"
echo "ssh       : $(systemctl is-active ssh 2>/dev/null)"
echo "ip        : $(ip -4 addr show scope global 2>/dev/null | awk '/inet /{print $2}' | paste -sd, -)"
echo "pkg_count : $(dpkg -l 2>/dev/null | grep -c '^ii')"
echo "--- key packages ---"
dpkg-query -W -f='  ${Package} ${Version}\n' \
  qtbase5-dev qttools5-dev libqt5svg5-dev libqt5x11extras5-dev \
  libbotan-2-dev libargon2-dev zlib1g-dev libqrencode-dev \
  libminizip-dev libpcsclite-dev libquazip5-dev \
  libxi-dev libxtst-dev xdotool wmctrl scrot 2>/dev/null
echo "--- latest build log tails (if any) ---"
for f in "$HOME"/work/baseline/*.log; do
  [ -e "$f" ] && { echo "## $f"; tail -n 8 "$f"; }
done
echo "===== VM REPORT END ====="
