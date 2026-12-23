#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
2253d8366b4051c7087fe63074612fccefc03187c370f4c13c36bfa9f1a149cb  damage/CONTRACT.md
8f94e09b9eadce62fc48a2f3ea458b3d47248a4f67e52e568925468a377ce9c5  damage/specs/Lib.antt
HASHES
mkdir -p ordered/damage
node damage/reference.mjs | tee ordered/damage/reference.json
cmp damage/results/reference.json ordered/damage/reference.json
sha256sum --strict -c damage/grids.sha256
python3 -B damage/model.py | tee ordered/damage/model.json
cmp damage/results/model.json ordered/damage/model.json
python3 -B -u damage/controls.py
