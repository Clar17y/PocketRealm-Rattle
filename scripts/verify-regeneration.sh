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
sha256sum --strict -c <<'HASHES'
6b4a3d884271423d79843bd4eb7922af9cfab10c81454a18231808824e90ca0a  regen/CONTRACT.md
d45fdd3cb305437031e8d740fa991addb7e31e1bf99321e1b64dee6794ac225c  regen/specs/Lib.antt
a96fdf891b3c2bfc21e93cef87016928b610e6e1a4cebeeea95a20a941cd0f7e  ordered/inputs.tsv
dd69749a585d516a21a5bfd1d4be1bc6b03c5e1bed20a01aa067193daffec3fd  ordered/expected.tsv
68161dc4bd6fc0cddc8e973da1b9911873811eb144058fa9da412a499138aba9  ordered/edge/inputs.tsv
1ca5d60b0dd535c72a321299a3b1b3291474ad77e35d0f630488d98831c7cd96  ordered/edge/expected.tsv
HASHES

"${bazel_cmd[@]}" build //regen:regen
"${bazel_cmd[@]}" test --test_output=errors //regen:regen_test
"${bazel_cmd[@]}" build //regen/replay:replay
for grid in ordered ordered/edge; do
    bazel-bin/regen/replay/replay < "$grid/inputs.tsv" > "$grid/actual.tsv"
    cmp "$grid/expected.tsv" "$grid/actual.tsv"
    printf 'PASS - %s matches TypeScript byte for byte (%s rows)\n' "$grid" "$(wc -l < "$grid/actual.tsv")"
done
