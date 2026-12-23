#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c boss/grids.sha256
"${bazel_cmd[@]}" build //boss/replay:replay
python3 -B -u boss/benchmark.py
