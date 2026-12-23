#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c windows/grids.sha256
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //windows/replay:replay
python3 -B -u windows/benchmark.py
