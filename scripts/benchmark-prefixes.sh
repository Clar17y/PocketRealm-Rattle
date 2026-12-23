#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c prefixes/grids.sha256
"${bazel_cmd[@]}" build //prefixes/replay:replay
python3 -B -u prefixes/benchmark.py
