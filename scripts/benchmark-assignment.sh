#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c assignment/grids.sha256
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //assignment/replay:replay //roles/replay:replay
python3 -B -u assignment/benchmark.py
python3 -B -u assignment/expanded.py
