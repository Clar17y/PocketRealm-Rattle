#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_grid
check_compiler

# Build before timing. The target requests verified whole-program O3 with fallback disabled.
"${bazel_cmd[@]}" build //bench:bench
python3 -u measure/compare.py
