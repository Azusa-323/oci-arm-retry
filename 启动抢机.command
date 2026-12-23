#!/bin/bash
set -e
cd "$HOME/.oci/arm-retry"
job="gui/$(id -u)/local.oci.arm-retry"
if launchctl print "$job" 2>/dev/null | grep -q 'state = running'; then echo "正在运行"; exit 0; fi
if test -f state.json; then
 ./cli/bin/python - <<'PY'
import json
d=json.load(open('state.json'))
if d.get('instance'):
 import runner
 plan=runner.stages()
 if not d.get('marker') or d.get('phase') not in ('complete','resize'):
  raise SystemExit('无法确认原机身份，禁止重复申请')
 if d.get('phase')=='complete' and tuple(d.get('current_size',()))==plan[-1]:
  raise SystemExit('已完成目标规格')
 d.update(phase='resize',due=0,ip_checks=0)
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
