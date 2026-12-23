#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
a9ad4ef87e6063a909df94053890ec6288d630e65448ec78d22d06d5ad298c09  windows/CONTRACT.md
990577413b906f4e38eb91dc351b3a5c41ba60bcde62e48c3eb302bd756738bf  windows/specs/Lib.antt
HASHES
mkdir -p ordered/windows
node windows/reference.mjs | tee ordered/windows/reference.json
cmp windows/results/reference.json ordered/windows/reference.json
sha256sum --strict -c windows/grids.sha256
python3 -B windows/model.py | tee ordered/windows/model.json
cmp windows/results/model.json ordered/windows/model.json
python3 -B -u windows/controls.py
