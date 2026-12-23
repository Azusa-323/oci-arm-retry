#!/bin/bash
set -eu
umask 077
cd "$HOME/.oci/arm-retry"
exec ./cli/bin/python -u runner.py
