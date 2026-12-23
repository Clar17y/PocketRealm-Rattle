#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c progression/grids.sha256
python3 -B -u progression/benchmark.py
