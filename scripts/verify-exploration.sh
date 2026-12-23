#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
717913899aa5ed7a0445f678a445aafc3d9e82abfdb6009cfc2e560b22a8f01b  exploration/CONTRACT.md
e9c5033a2cef283b69ac535c2cac731e60face5363eb8a31f95210a50925a7a5  exploration/specs/Lib.antt
HASHES
mkdir -p ordered/exploration
node exploration/routes.mjs > ordered/exploration/routes.json
cmp exploration/results/routes.json ordered/exploration/routes.json
node exploration/reference.mjs | tee ordered/exploration/reference.json
cmp exploration/results/reference.json ordered/exploration/reference.json
sha256sum --strict -c exploration/grids.sha256
python3 -B exploration/model.py | tee ordered/exploration/model.json
cmp exploration/results/model.json ordered/exploration/model.json
python3 -B -u exploration/controls.py
cmp exploration/results/native.json ordered/exploration/native.json
