#!/bin/bash
set -e
cd "$HOME/.oci/arm-retry"
job="gui/$(id -u)/local.oci.arm-retry"
if launchctl print "$job" 2>/dev/null | grep -q 'state = running'; then echo "正在运行"; exit 0; fi
if test -f state.json; then
 ./cli/bin/python - <<'PY'
import json
d=json.load(open('state.json'))
if d.get('instance'):raise SystemExit('已检测到实例，禁止重复申请')
if d.get('done'):
 d['done']=False
 d['status']='准备重新检查'
 with open('state.tmp','w') as f:json.dump(d,f)
 import os
 os.replace('state.tmp','state.json')
PY
fi
launchctl enable "$job"
launchctl bootout "$job" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/local.oci.arm-retry.plist"
