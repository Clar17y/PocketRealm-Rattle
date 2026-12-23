#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
a542aae614b234d0c82eb641cad5c49ecc251e98584315e5992adce93667beee  assignment/CONTRACT.md
28f7e642231eaa107d86791a7b0e3a57558b23a9f28f3d6a1706a2b7439697b9  assignment/specs/Lib.antt
HASHES
mkdir -p ordered/{assignment,roles}
node roles/reference.mjs > ordered/roles/reference.json
cmp roles/results/reference.json ordered/roles/reference.json
sha256sum --strict -c roles/grids.sha256
node assignment/reference.mjs | tee ordered/assignment/reference.json
cmp assignment/results/reference.json ordered/assignment/reference.json
sha256sum --strict -c assignment/grids.sha256
python3 -B assignment/model.py | tee ordered/assignment/model.json
cmp assignment/results/model.json ordered/assignment/model.json
python3 -B -u assignment/controls.py
python3 -B assignment/wire.py
