# 日志摘要（完整日志见 VM 上的 selftest-a/b/logs，按要求不入库）

## 轮次 A

### configure.log（尾部 8 行）
```text
This warning is for project developers.  Use -Wno-dev to suppress it.

-- Generating done
-- Build files have been written to: /home/yu/work/adapt/selftest-a/build
# exit: 0
# timed_out: False
# duration: 1.688s
# finished: 2026-12-09T10:33:39+08:00
```

### build.log（尾部 6 行）
```text
[372/373] Building CXX object src/cli/CMakeFiles/keepassxc-cli.dir/keepassxc-cli.cpp.o
[373/373] Linking CXX executable src/cli/keepassxc-cli
# exit: 0
# timed_out: False
# duration: 125.146s
# finished: 2026-12-09T10:35:44+08:00
```

## 轮次 B

### configure.log（尾部 8 行）
```text
This warning is for project developers.  Use -Wno-dev to suppress it.

-- Generating done
-- Build files have been written to: /home/yu/work/adapt/selftest-b/build
# exit: 0
# timed_out: False
# duration: 1.638s
# finished: 2026-12-09T10:22:42+08:00
```

### build.log（尾部 6 行）
```text
[372/373] Building CXX object src/cli/CMakeFiles/keepassxc-cli.dir/keepassxc-cli.cpp.o
[373/373] Linking CXX executable src/cli/keepassxc-cli
# exit: 0
# timed_out: False
# duration: 125.929s
# finished: 2026-12-09T10:24:48+08:00
```
