#!/usr/bin/env bash
# Shared preflight for the Linux reproduction scripts.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export LC_ALL=C.UTF-8
unset NODE_OPTIONS NODE_COMPILE_CACHE NODE_PATH
bazel_cmd=(bazel --batch --ignore_all_rc_files)

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

check_pin() {
    [[ $(git -C "$1" rev-parse --verify HEAD) == "$2" ]] || fail "Expected $1 at $2"
}

check_pin game 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31
check_pin deps/rattle 3237c1496bb7566637d2bacf51c67d8c984d4e56
sha256sum --strict -c <<'HASHES'
d2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a  game/packages/game-engine/src/turns/turnCalculator.ts
f01b19810d3b73cf50e1280d163014e29d42658b7ce5bd119fe714352522710e  game/packages/shared/src/constants/gameConstants.ts
e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6  game/apps/api/src/services/turnBankService.ts
HASHES

check_node() {
    [[ $(node --version) == v24.24.0 ]] || fail 'Use Node v24.24.0 to reproduce this run.'
}

check_grid() {
    sha256sum --strict -c <<'HASHES'
601009250ed8b55e37078a22f29bac709516105262f390ee22b50f0beb8d763b  ordered/spend.in
4124c077644a0646a4819cd081a74a504bc858674dfc0e24892a13fbca02e539  ordered/spend.expected
HASHES
}

check_compiler() {
    local build=deps/rattle/rattle/build
    [[ -x $build/rattle ]] || fail 'Build the pinned Rattle compiler first. See README.md.'
    cmp "$build/stage4/rattle" "$build/stage5/rattle"
    cmp "$build/stage5/rattle" "$build/rattle"
    sha256sum "$build/rattle"
}
