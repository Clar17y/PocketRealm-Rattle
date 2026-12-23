#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c rotation/grids.sha256
"${bazel_cmd[@]}" build //rotation/replay:replay
python3 -B -u rotation/benchmark.py
python3 -B -u rotation/lengths.py
