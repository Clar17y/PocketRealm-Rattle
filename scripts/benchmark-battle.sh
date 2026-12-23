#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c battle/grids.sha256
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //battle/replay:replay //duel/replay:replay
python3 -B -u battle/benchmark.py
