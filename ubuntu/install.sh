#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [[ $(uname -s) != Linux || $(id -un) != ubuntu || "$HOME" != /home/ubuntu ]]; then
    echo '请在 Ubuntu 上以 ubuntu 用户运行，主目录应为 /home/ubuntu。' >&2
    exit 1
fi
dir="$HOME/.oci/arm-retry"
unit=/etc/systemd/system/oci-arm-retry.service
if [[ -e "$unit" || -e "$dir/runner.py" || -e "$dir/state.json" ]]; then
    echo '已存在安装或任务记录，退出以保留原配置。' >&2
    exit 1
fi
mkdir -p "$dir"
chmod 700 "$dir"
python3 -m venv "$dir/cli"
"$dir/cli/bin/python" -m pip install --no-cache-dir -r requirements.txt
systemd-analyze verify ubuntu/oci-arm-retry.service
install -m 600 runner.py guard.py daily.py extras.py LICENSE "$dir/"
if [[ ! -e "$dir/resize.json" ]]; then
    install -m 600 resize.json "$dir/"
fi
touch "$dir/provision.log"
sudo install -m 644 -o root -g root ubuntu/oci-arm-retry.service "$unit"
sudo systemctl daemon-reload
echo '安装完成，尚未启动。按 ubuntu/README.md 配置凭据并完成只读检查。'
