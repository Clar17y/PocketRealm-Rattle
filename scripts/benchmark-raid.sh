#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c raid/grids.sha256
[[ -f ordered/raid/game.mjs ]] || fail 'Run scripts/prepare-raid.sh first.'
printf '%s  %s\n' 083c87ed54f5c608d15359d9c3ec8a0e1e8f7681875c80e5817a3d024b5e2cba ordered/raid/game.mjs |
    sha256sum --strict -c
"${bazel_cmd[@]}" build //raid/replay:replay
cmp bazel-bin/raid/replay/replay{,.verdict}
python3 -B -u raid/measure.py
