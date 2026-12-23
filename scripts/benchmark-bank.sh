#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c bank/grids.sha256
"${bazel_cmd[@]}" build //bank/replay:replay
cmp bazel-bin/bank/replay/replay{,.verdict}
[[ ! -e bazel-bin/bank/replay/replay.verdict.axioms ]] || fail 'Unexpected bank axioms'
python3 -B -u bank/benchmark.py
