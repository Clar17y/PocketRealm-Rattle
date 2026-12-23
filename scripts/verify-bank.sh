#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
346f51895dfa5e1a82f18825458fe4ad414be407c1c3834f1454938a92583307  bank/CONTRACT.md
d35400bb2e3ec057a1fa33d1c96a2a52e1b45769cd25148072c94943b6fbc7b6  bank/specs/Lib.antt
d189b25d066b57a8e0b7bb269ede3a2b2f23d8a8f59a867b6b0c8a7fbb79e2d4  src/lib.rt
55ca3d6a26c3eb6193d72c6be43b253abbb7cea3e02c6efc6c5598bf018c2e0e  specs/Lib.antt
ab2a27f948faa1b5bb5b843d56201a57b77d702c5c84294329c1c5927038544c  regen/src/lib.rt
d45fdd3cb305437031e8d740fa991addb7e31e1bf99321e1b64dee6794ac225c  regen/specs/Lib.antt
HASHES
mkdir -p ordered/bank
node bank/reference.mjs | tee ordered/bank/summary.json
sha256sum --strict -c bank/grids.sha256
"${bazel_cmd[@]}" test --test_output=errors //bank:bank_test
"${bazel_cmd[@]}" build //bank/replay:replay
bin=bazel-bin/bank/replay/replay
cmp "$bin" "$bin.verdict"
[[ ! -e $bin.verdict.axioms ]] || fail 'Unexpected bank axioms.'
for grid in calls proposals choices; do
    "$bin" "$grid" < "ordered/bank/$grid.in" > "ordered/bank/$grid.actual"
    cmp "ordered/bank/$grid.expected" "ordered/bank/$grid.actual"
    printf 'PASS %s rows=%s\n' "$grid" "$(wc -l < "ordered/bank/$grid.actual")"
done
python3 -B -u bank/controls.py
