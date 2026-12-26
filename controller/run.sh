#!/bin/bash
set -eu
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
cd "$(dirname "$0")/.."
export D="${HEAVEN_RUN:-$HOME/.heaven-bench/round1}"
export USER="$(id -un)" LANG=en_US.UTF-8
export LONG_CLIENTS="${LONG_CLIENTS:-$PWD/controller/long_clients}"
source suites/longhaul/local.sh
case "$1" in
long) shift; exec python3.12 -B -u controller/long.py "$@";;
*) exec python3.12 -B -u controller/core.py "$@";;
esac

