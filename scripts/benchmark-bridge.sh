#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c duel/grids.sha256
cmp ordered/bridge/rattle ordered/bridge/rattle.verdict
cpu=$(python3 -c 'import os; print(max(os.sched_getaffinity(0)))')
taskset -c "$cpu" node bridge/benchmark.mjs
