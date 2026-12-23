#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c traversal/grids.sha256
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //traversal/replay:replay //exploration/replay:replay
python3 -B -u traversal/benchmark.py
python3 -B -u traversal/cost.py
