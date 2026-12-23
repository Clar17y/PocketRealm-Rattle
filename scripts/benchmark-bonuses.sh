#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c bonuses/grids.sha256
"${bazel_cmd[@]}" build //bonuses/replay:replay
python3 -B -u bonuses/benchmark.py
