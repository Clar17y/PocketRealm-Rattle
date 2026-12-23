#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c actions/grids.sha256
"${bazel_cmd[@]}" build //actions/replay:replay
python3 -B -u actions/benchmark.py
