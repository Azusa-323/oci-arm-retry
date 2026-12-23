#!/bin/bash
cd "$HOME/.oci/arm-retry" || exit 1
if test -s RESULT.txt; then cat RESULT.txt; else echo '还未获取到公网 IP。'; fi
