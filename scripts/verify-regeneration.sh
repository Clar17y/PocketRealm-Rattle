#!/usr/bin/env bash
# Use the pinned game and an existing compiler. Run scripts/prepare.sh first.
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
mkdir -p ordered/edge
runner=(node measure/check-regeneration.mjs game)
"${runner[@]}" --summary | tee ordered/edge/summary.json
"${runner[@]}" --inputs > ordered/edge/inputs.tsv
"${runner[@]}" --expected > ordered/edge/expected.tsv
check_regeneration

"${bazel_cmd[@]}" build //regen:regen
"${bazel_cmd[@]}" test --test_output=errors //regen:regen_test
"${bazel_cmd[@]}" build //regen/replay:replay
cmp bazel-bin/regen/replay/replay{,.verdict}
for grid in ordered ordered/edge; do
    bazel-bin/regen/replay/replay < "$grid/inputs.tsv" > "$grid/actual.tsv"
    cmp "$grid/expected.tsv" "$grid/actual.tsv"
    printf 'PASS - %s matches TypeScript byte for byte (%s rows)\n' "$grid" "$(wc -l < "$grid/actual.tsv")"
done

python3 -B regen/controls.py
