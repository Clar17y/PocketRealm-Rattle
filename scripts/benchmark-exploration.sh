#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c exploration/grids.sha256
"${bazel_cmd[@]}" build //exploration/replay:replay
python3 -B -u exploration/benchmark.py
