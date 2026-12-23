#!/bin/bash
set -e
job="gui/$(id -u)/local.oci.arm-retry"
launchctl disable "$job"
if launchctl print "$job" >/dev/null 2>&1; then launchctl bootout "$job"; fi
echo "已停止并关闭登录自启，再次启动可恢复。"
