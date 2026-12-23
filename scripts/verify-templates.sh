#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
30da76ed0de5e3a9dccbd881372fae641b4a6da179d3fc0e7dae18fbb8d9c9fb  templates/CONTRACT.md
1c4f2137b2696f9a453396f43947098a9fc215437d529d592f83a8704bee4bb8  templates/specs/Lib.antt
HASHES
mkdir -p ordered/templates
node templates/battles.mjs > ordered/templates/battles.json
cmp templates/results/battles.json ordered/templates/battles.json
node templates/reference.mjs | tee ordered/templates/reference.json
cmp templates/results/reference.json ordered/templates/reference.json
sha256sum --strict -c templates/grids.sha256
python3 -B templates/model.py | tee ordered/templates/model.json
cmp templates/results/model.json ordered/templates/model.json
python3 -B -u templates/controls.py
