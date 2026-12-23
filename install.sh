#!/bin/bash
set -eu
umask 077
cd "$(dirname "$0")"
dir="$HOME/.oci/arm-retry"
job="$HOME/Library/LaunchAgents/local.oci.arm-retry.plist"
if [[ -e "$job" || -e "$dir/runner.py" || -e "$dir/cli" ]]; then
  echo "检测到已有安装，已退出以保护当前配置和任务。"
  exit 1
fi
mkdir -p "$dir" "$(dirname "$job")"
python3 -m venv "$dir/cli"
"$dir/cli/bin/python" -m pip install -r requirements.txt
if [[ ! -e "$dir/resize.json" ]]; then cp resize.json "$dir/"; fi
cp runner.py guard.py daily.py extras.py grab-arm.sh "$dir/"
touch "$dir/provision.log"
python3 - "$dir" "$job" <<'PY'
import plistlib,sys
d,path=sys.argv[1:]
job=dict(Label='local.oci.arm-retry',RunAtLoad=True,KeepAlive=False,
         ProgramArguments=['/bin/bash',d+'/grab-arm.sh'],
         StandardOutPath=d+'/provision.log',StandardErrorPath=d+'/provision.log')
with open(path,'xb') as f:plistlib.dump(job,f)
PY
launchctl disable "gui/$(id -u)/local.oci.arm-retry"
echo "安装完成，尚未启动。按 README 配置后使用启动抢机.command。"
