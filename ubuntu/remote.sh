#!/usr/bin/env bash
set -euo pipefail
host=${1:-}
if [[ ! "$host" =~ ^[a-zA-Z0-9][a-zA-Z0-9._@-]*$ ]]; then
    echo "用法：bash ubuntu/remote.sh SSH别名或ubuntu@主机 status|logs|report|push" >&2
    exit 1
fi
case "${2:-status}" in
    status) ssh "$host" 'systemctl status oci-arm-retry --no-pager; cd ~/.oci/arm-retry && tail -n 12 provision.log; if test -s RESULT.txt; then cat RESULT.txt; fi' ;;
    logs) ssh "$host" 'tail -n 50 -F ~/.oci/arm-retry/provision.log' ;;
    report)
        umask 077
        dir="$HOME/.oci/arm-retry/server-reports/$host"
        mkdir -p "$dir"
        scp "$host:/home/ubuntu/.oci/arm-retry/reports/*.html" "$dir/"
        echo "$dir/index.html"
        if [[ $(uname -s) == Darwin ]]; then open "$dir/index.html"; fi ;;
    push) ssh -t "$host" 'cd ~/.oci/arm-retry && ./cli/bin/python extras.py' ;;
    *) echo '可用操作为 status、logs、report、push' >&2; exit 1 ;;
esac
