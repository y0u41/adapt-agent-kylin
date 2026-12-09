# 两次运行一致性自测

> 对比 A/B 两次独立运行；时间戳、耗时、临时路径不参与一致性判断。

结论：**通过**

| 检查 | A | B | 结果 |
|---|---|---|---|
| state.status | ok | ok | OK |
| source_sha256 | 16a8719f7652b6f11188298697a3e699b5851a3a83bf07c8ede0f06e201782ee | 16a8719f7652b6f11188298697a3e699b5851a3a83bf07c8ede0f06e201782ee | OK |
| plan | {"build_type": "Release", "cmake_args": ["-DCMAKE_BUILD_TYPE=Release", "-DWITH_TESTS=OFF", "-DWITH_XC_ALL=ON", "-DWITH_XC_DOCS=OFF", "-G", "Ninja"], "disable... | {"build_type": "Release", "cmake_args": ["-DCMAKE_BUILD_TYPE=Release", "-DWITH_TESTS=OFF", "-DWITH_XC_ALL=ON", "-DWITH_XC_DOCS=OFF", "-G", "Ninja"], "disable... | OK |
| decisions | [] | [] | OK |
| artifacts | {"counts": {"appdata": 1, "binaries": 3, "deb": 1, "desktop": 1, "icons": 9, "libraries": 1, "mime": 1, "translations": 41}, "items": [["keepassxc_2.7.4-1kyl... | {"counts": {"appdata": 1, "binaries": 3, "deb": 1, "desktop": 1, "icons": 9, "libraries": 1, "mime": 1, "translations": 41}, "items": [["keepassxc_2.7.4-1kyl... | OK |
| profile | {"completeness": {"missing": [], "passed": 15, "total": 15}, "desktop": {"categories": "Utility;Security;Qt;", "exec": "keepassxc %f", "file": "org.keepassxc... | {"completeness": {"missing": [], "passed": 15, "total": 15}, "desktop": {"categories": "Utility;Security;Qt;", "exec": "keepassxc %f", "file": "org.keepassxc... | OK |
| verify | {"deb_readable": true, "desktop_ok": true, "install_ok": true, "ldd_missing": [], "version_output": "KeePassXC 2.7.4-snapshot"} | {"deb_readable": true, "desktop_ok": true, "install_ok": true, "ldd_missing": [], "version_output": "KeePassXC 2.7.4-snapshot"} | OK |
| report.chapters | 8 | 8 | OK |
| deb.fields | {"Architecture": "amd64", "Depends": "libargon2-1 (>= 0~20171227), libbotan-2-12, libc6 (>= 2.29), libgcc-s1 (>= 3.0), libminizip1 (>= 1.1), libpcsclite1 (>=... | {"Architecture": "amd64", "Depends": "libargon2-1 (>= 0~20171227), libbotan-2-12, libc6 (>= 2.29), libgcc-s1 (>= 3.0), libminizip1 (>= 1.1), libpcsclite1 (>=... | OK |
| deb.size | 4783404 | 4780288 | OK |
| build.duration | 125.147 | 125.93 | OK |

## 环境与输入

- A：`docs\runs\2026-12-09-clean-ab/a`
- B：`docs\runs\2026-12-09-clean-ab/b`
