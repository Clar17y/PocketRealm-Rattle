#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
23fa3565cdbb69277e2e8c9e0a864b74b90a7b89b32896de2d7725bc5d418e77  power/CONTRACT.md
7511f9f2eb258d0f4aa5306f6e38a7d34629b86032deb7554cd7ec0b3ff7d0f7  power/specs/Lib.antt
HASHES
mkdir -p ordered/{accuracy,exploration,power}
# This earlier numerical fixture takes the saved service handoff as an input.
cp exploration/results/routes.json ordered/exploration/routes.json
node accuracy/reference.mjs > ordered/accuracy/reference.json
node exploration/reference.mjs > ordered/exploration/reference.json
sha256sum --strict -c accuracy/grids.sha256
sha256sum --strict -c exploration/grids.sha256
python3 -B power/history.py
node power/reference.mjs > ordered/power/reference.json
cmp power/results/reference.json ordered/power/reference.json
sha256sum --strict -c power/grids.sha256
python3 -B power/model.py > ordered/power/model.json
cmp power/results/model.json ordered/power/model.json
node --use-std-math-pow power/runtime.mjs > ordered/power/runtime.json
node --no-use-std-math-pow power/runtime.mjs > ordered/power/legacy.json
cmp power/results/runtime.json ordered/power/runtime.json
cmp power/results/legacy.json ordered/power/legacy.json
# A cold output directory backed by an action cache can omit intermediate files.
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' //power/replay:replay
python3 -B -u power/controls.py
