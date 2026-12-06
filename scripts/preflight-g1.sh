#!/usr/bin/env bash
# G1 预检：确认这台麒麟虚拟机是否满足"场景 A"的前提。
# 用法：bash preflight-g1.sh
# 只读检查，不安装、不修改任何东西。

pass=0; fail=0; warn=0
ok()   { printf '[PASS] %s\n' "$1"; pass=$((pass+1)); }
bad()  { printf '[FAIL] %s\n' "$1"; fail=$((fail+1)); }
note() { printf '[WARN] %s\n' "$1"; warn=$((warn+1)); }

echo "===== G1 预检 ====="

# 1. 系统
os="$(cat /etc/kylin-release 2>/dev/null || head -1 /etc/os-release 2>/dev/null)"
[ -n "$os" ] && ok "系统: $os" || bad "无法识别系统版本"
arch="$(uname -m)"
[ "$arch" = "x86_64" ] && ok "架构: $arch" || bad "架构不是 x86_64: $arch"
kernel="$(uname -r)"
ok "内核: $kernel"

# 2. 会话必须是 X11
if [ "${XDG_SESSION_TYPE:-unknown}" = "x11" ]; then
  ok "会话: x11"
else
  bad "会话不是 x11（当前 ${XDG_SESSION_TYPE:-unknown}）—— GUI 自动化会失效"
fi

# 3. 是否需要重启
if [ -f /var/run/reboot-required ]; then
  note "系统提示需要重启（/var/run/reboot-required 存在）——建议先重启再拍快照"
else
  ok "无需重启"
fi

# 4. 必需工具链
for c in gcc cmake ninja git pkg-config; do
  if command -v "$c" >/dev/null 2>&1; then
    ok "命令存在: $c"
  else
    bad "缺少命令: $c（先执行 sudo apt -y install $c 对应包）"
  fi
done

# 5. 必需存在、且必须"不存在"的包
need_absent="qtbase5-dev libbotan-2-dev"
for p in $need_absent; do
  if dpkg -s "$p" >/dev/null 2>&1; then
    bad "包已安装: $p —— 场景 A 无法触发，需回滚到干净快照"
  else
    ok "包未安装（符合场景 A）: $p"
  fi
done

# 6. 磁盘：根分区 + 工作分区（60G 方案下工作目录应放 /data）
avail="$(df -Pk / | awk 'NR==2{print int($4/1024/1024)}')"
if [ "${avail:-0}" -ge 15 ]; then
  ok "根分区可用: ${avail} GB"
elif [ "${avail:-0}" -ge 10 ]; then
  note "根分区可用 ${avail} GB，偏紧（工作目录务必放 /data）"
else
  bad "根分区可用不足 10 GB: ${avail} GB"
fi

work_target="/data/work"
[ -d "$work_target" ] || work_target="$HOME/work"
if [ -d "$work_target" ]; then
  wavail="$(df -Pk "$work_target" | awk 'NR==2{print int($4/1024/1024)}')"
  if [ "${wavail:-0}" -ge 10 ]; then
    ok "工作分区可用: ${wavail} GB ($work_target)"
  else
    bad "工作分区可用不足 10 GB: ${wavail} GB ($work_target)"
  fi
else
  note "未找到工作目录（/data/work 或 ~/work），先创建再跑场景"
fi

# 7. CPU / 内存配比（vCPU 多但内存小会在编译期 OOM）
cores="$(nproc)"
if [ "$cores" -ge 4 ]; then
  ok "vCPU: ${cores}"
elif [ "$cores" -eq 2 ]; then
  note "vCPU 只有 2 个：完整构建预计 40–60 分钟"
else
  bad "vCPU 少于 2 个，无法编译"
fi

mem_gb="$(awk '/MemTotal/{print int($2/1024/1024)}' /proc/meminfo)"
if [ "${mem_gb:-0}" -ge 5 ]; then
  ok "内存: ${mem_gb} GB"
elif [ "${mem_gb:-0}" -ge 3 ]; then
  note "内存 ${mem_gb} GB：G1（只做 configure）够用；G2 完整构建必须 ninja -j2，否则 OOM"
else
  bad "内存不足 3 GB: ${mem_gb} GB —— 加到 4 GB 再继续"
fi

# 7. VMware 工具（拖拽/剪贴板）
if dpkg -s open-vm-tools >/dev/null 2>&1; then
  ok "open-vm-tools 已安装"
else
  note "open-vm-tools 未安装：拖拽/剪贴板可能不可用（不影响编译）"
fi

echo "-------------------"
printf '结果: PASS=%d FAIL=%d WARN=%d\n' "$pass" "$fail" "$warn"
if [ "$fail" -eq 0 ]; then
  echo "结论: READY —— 可以继续拍快照并跑场景 A"
  exit 0
else
  echo "结论: NOT READY —— 先解决上面 [FAIL] 项"
  exit 1
fi
