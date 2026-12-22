#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_grid
check_compiler

"${bazel_cmd[@]}" build //:turns //replay:replay
"${bazel_cmd[@]}" test --test_output=errors //:turns_test
bazel-bin/replay/replay < ordered/spend.in > ordered/spend.actual
if ! cmp ordered/spend.expected ordered/spend.actual; then
    python3 replay/project.py diff ordered
    exit 1
fi
printf 'PASS - all 1,000,000 spending results match.\n'

# Create sibling packages with identical contracts, proofs and test cases.
controls=$(mktemp -d proof_controls_XXXXXXXX)
trap 'rm -rf -- "$controls"' EXIT
for variant in mutant equivalent; do
    pkg="$controls/$variant"
    mkdir -p "$pkg"/{src,specs,proofs}
    cp specs/Lib.antt "$pkg/specs/"
    cp proofs/Lib.antt "$pkg/proofs/"
    sed "s/turns/$variant/g" BUILD.bazel > "$pkg/BUILD.bazel"
done

body='if balance < cost { None } else { Some(balance - cost) }'
[[ $(grep -Fc "$body" src/lib.rt) == 1 ]] || fail 'Expected a single guarded subtraction.'
sed "s/$body/if balance <= cost { None } else { Some(balance - cost) }/" src/lib.rt > "$controls/mutant/src/lib.rt"
sed "s/$body/balance.checked_sub(cost)/" src/lib.rt > "$controls/equivalent/src/lib.rt"

# A compilation error alone is insufficient. Require the exact-spend counterexample.
log=ordered/mutant.log
if "${bazel_cmd[@]}" build "//$controls/mutant:mutant" > "$log" 2>&1; then
    fail 'Rejecting an exact spend unexpectedly passed verification.'
fi
for fragment in 'goal returns-clause-outcome,' 'goal returns-clause-exact,' \
    '`known.args.balance` = `1`, `known.args.cost` = `1`' '`std.Option.none`'; do
    grep -Fq "$fragment" "$log" || fail "Missing expected proof evidence. Inspect $log."
done
printf 'PASS - verifier rejected balance 1, cost 1 returning None. See %s.\n' "$log"

"${bazel_cmd[@]}" test --test_output=errors "//$controls/equivalent:equivalent_test"
printf 'PASS - checked_sub satisfies the same contract and boundary tests.\n'
