#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
94b33590db37a5e9cf0c665d16be07a777bbf8dd0c2455cefa91957c5818fd91  support/CONTRACT.md
115fb9f54bdaeba8f8b471292848d28b4b554cdb9fdcf048b210da1ce09e5ad8  support/specs/Lib.antt
HASHES
mkdir -p ordered/support
node support/raid.mjs > ordered/support/raid.json
cmp support/results/raid.json ordered/support/raid.json
node support/reference.mjs | tee ordered/support/reference.json
cmp support/results/reference.json ordered/support/reference.json
sha256sum --strict -c support/grids.sha256
python3 -B support/model.py | tee ordered/support/model.json
cmp support/results/model.json ordered/support/model.json
python3 -B -u support/controls.py
