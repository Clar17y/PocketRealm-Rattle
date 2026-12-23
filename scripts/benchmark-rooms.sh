#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c rooms/grids.sha256
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //rooms/replay:replay //expedition/replay:replay
python3 -B -u rooms/benchmark.py
