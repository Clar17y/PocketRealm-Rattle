#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
ca3e1608f121da63cc0f672a633fae33ecc014b5b6e814a7e0ca6b4bcbe64702  resources/CONTRACT.md
74a75e99ebf0a4b4a945ff78d2f5b3dfa64194ebfaadb17360458e319412f010  resources/specs/Lib.antt
HASHES
mkdir -p ordered/resources
node resources/reference.mjs | tee ordered/resources/summary.json
cmp resources/results/summary.json ordered/resources/summary.json
sha256sum --strict -c resources/grids.sha256
python3 -B resources/model.py | tee ordered/resources/model.json
cmp resources/results/model.json ordered/resources/model.json
python3 -B -u resources/controls.py
