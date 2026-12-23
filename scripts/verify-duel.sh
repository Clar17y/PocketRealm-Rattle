#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
d13946067863b9ec79e040215ca195d20d7ee0304554e5a34151ebdce7073c61  duel/CONTRACT.md
42d9933f3eb4a8469babcfbea2c4a2e5ee7307bfc845eba32df010e8a25e7faa  duel/specs/Lib.antt
HASHES
mkdir -p ordered/duel
node duel/reference.mjs | tee ordered/duel/reference.json
cmp duel/results/reference.json ordered/duel/reference.json
sha256sum --strict -c duel/grids.sha256
python3 -B duel/model.py | tee ordered/duel/model.json
cmp duel/results/model.json ordered/duel/model.json
python3 -B -u duel/controls.py
