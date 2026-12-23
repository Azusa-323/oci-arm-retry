#!/bin/bash
cd "$HOME/.oci/arm-retry" || exit 1
if launchctl print "gui/$(id -u)/local.oci.arm-retry" 2>/dev/null | grep -q '^ running\|^[[:space:]]*state = running'; then echo "后台任务运行中"; else echo "后台任务未运行"; fi
./cli/bin/python - <<'PY'
import json,datetime
d=json.load(open('state.json'))
print("当前阶段",{'resize':'原机扩容到 2 核 12 GB','complete':'扩容完成'}.get(d.get('phase'),'申请 1 核 6 GB'))
print("升级后整轮缺货次数",d.get("rounds",0))
print("原机扩容尝试",d.get('resize_count',0),"次")
print("累计申请" ,sum(d['counts'].values()),"次，其中库存不足",d['capacity'],"次")
for a,n in sorted(d['counts'].items()):print(a.split(':')[-1],n,"次")
print("最新状态",d["status"])
if d['due'] and not d.get('done'):print("计划复查",datetime.datetime.fromtimestamp(d['due']).strftime('%m-%d %H:%M:%S'))
PY
