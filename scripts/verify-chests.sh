#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
90b52e1b44ff4edb60b67c93702eae5b8aac96dbb8d152ff5c6a34d7ca62830c  chests/CONTRACT.md
0f72d7e0b80318f65e697c430ff66fdba7dc6bf13fd77cf58c2f7e005bbb6e87  chests/specs/Lib.antt
HASHES
mkdir -p ordered/chests
node chests/reference.mjs | tee ordered/chests/reference.json
cmp chests/results/reference.json ordered/chests/reference.json
sha256sum --strict -c chests/grids.sha256
python3 -B chests/model.py | tee ordered/chests/model.json
cmp chests/results/model.json ordered/chests/model.json
python3 -B -u chests/controls.py
