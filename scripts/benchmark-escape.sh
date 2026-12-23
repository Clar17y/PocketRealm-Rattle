#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c escape/grids.sha256
"${bazel_cmd[@]}" build //escape/replay:replay
python3 -B -u escape/benchmark.py
