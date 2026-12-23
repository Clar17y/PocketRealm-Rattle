#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
2e1579816c7dd91df1424eb287db5f4e671a68a3cc923ff54e886c21fa8f1e0b  roster/CONTRACT.md
a2c662e2ce10fd18932c8e2d6b66f99a9a3ef23bf381f667a9b79ce211d7342e  roster/specs/Lib.antt
HASHES
mkdir -p ordered/{roster,spawns}
cp spawns/results/routes.json ordered/spawns/routes.json
node spawns/reference.mjs > ordered/spawns/reference.json
cmp spawns/results/reference.json ordered/spawns/reference.json
sha256sum --strict -c spawns/grids.sha256
node roster/reference.mjs | tee ordered/roster/reference.json
cmp roster/results/reference.json ordered/roster/reference.json
sha256sum --strict -c roster/grids.sha256
python3 -B roster/model.py | tee ordered/roster/model.json
cmp roster/results/model.json ordered/roster/model.json
python3 -B -u roster/controls.py
python3 -B roster/wire.py
