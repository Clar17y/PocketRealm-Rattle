#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_compiler
sha256sum --strict -c raid/grids.sha256
sha256sum --strict -c <<'HASHES'
0111585bdbe2e369a7ccc1ec1baf1bb267e52adc7f0e0da5989522e5e018a4fa  raid/CONTRACT.md
ab91a2448182b0bc3ad95eccd8ef446fbbe85ff5177f86e97aa506e8fe63ba40  raid/specs/Lib.antt
HASHES
"${bazel_cmd[@]}" build //raid:raid
"${bazel_cmd[@]}" test --test_output=errors //raid:raid_test
"${bazel_cmd[@]}" build --profile=ordered/raid/replay.profile.gz //raid/replay:replay
binary=bazel-bin/raid/replay/replay
cmp "$binary" "$binary.verdict"
# For an ordinary verified binary the pinned _binary_impl declares this file
# only when axioms were requested (rattle/bazel/rules.bzl, lines 243–245).
[[ ! -s $binary.verdict.axioms ]] || fail 'Unexpected axioms in the linked raid binary.'
sha256sum "$binary"
for grid in damage round series; do
    mode=round
    if [[ $grid == damage ]]; then mode=damage; fi
    "$binary" "$mode" < "ordered/raid/$grid.in" > "ordered/raid/$grid.actual"
    if ! cmp "ordered/raid/$grid.expected" "ordered/raid/$grid.actual"; then
        printf 'Replay mismatch in %s. Checking the recorded rows.\n' "$grid" >&2
        python3 -B raid/model.py actual
        exit 1
    fi
    printf 'PASS %s rows=%s\n' "$grid" "$(wc -l < "ordered/raid/$grid.actual")"
done
python3 -B -u raid/controls.py
