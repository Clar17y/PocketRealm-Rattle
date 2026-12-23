#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"

# Shared with benchmark-turnbridge.sh so both check the same local build.
turnbridge_preflight() {
    [[ $(uname -s) == Linux ]] || fail 'Run on Linux.'
    check_node
    check_compiler
    sha256sum --strict -c <<'HASHES'
831ba4e6e3f742f4a86e64a31c02f1ddae21436b4d26aa19e1ef5087fdab1e0a  turnbridge/CONTRACT.md
55504d9e3d8aca7e4df2590fe10e2527cb21388e137af34f7daaa2b49e4c027b  turnbridge/specs/Lib.antt
HASHES
    mkdir -p ordered/turnbridge
}

build_turnbridge_worker() {
    # The target requests whole-program O3 with fallback disabled.
    "${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //turnbridge/worker:worker
    export RATTLE_TURN_WORKER="$PWD/bazel-bin/turnbridge/worker/worker"
    local worker=$RATTLE_TURN_WORKER
    [[ -f $worker && -x $worker ]] || fail 'Missing executable turnbridge worker.'
    cmp "$worker" "$worker.verdict"
    [[ ! -e $worker.verdict.axioms && ! -L $worker.verdict.axioms ]] || fail 'Unexpected worker axioms.'
    sha256sum "$worker"
}

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
    return
fi
[[ $# == 1 && $1 == /* && -d $1 ]] || fail "Usage: $0 /absolute/path/to/node_modules (Vitest 4.0.18)"
turnbridge_preflight
python3 -B turnbridge/controls.py
build_turnbridge_worker
python3 -B turnbridge/wire.py "$RATTLE_TURN_WORKER"
out=ordered/turnbridge
node --test --test-reporter=tap turnbridge/{channel,transport}.test.mjs | tee "$out/node.tap"
grep -qx '# pass 22' "$out/node.tap" && grep -qx '# skipped 0' "$out/node.tap" ||
    fail 'Expected all 22 transport tests to pass without skips.'
python3 -B -m unittest discover -s turnbridge -p test_timing.py
python3 -B -m unittest discover -s turnbridge/results
python3 -B turnbridge/results/check.py
node turnbridge/compare.mjs > "$out/comparison.json"
node turnbridge/outage.mjs > "$out/outage.json"
node turnbridge/vitest.mjs "$1" > "$out/vitest.json"
for suite in comparison outage vitest; do
    cmp "turnbridge/results/$suite.json" "$out/$suite.json"
done
