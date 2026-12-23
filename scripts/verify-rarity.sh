#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
b03c0f978b9c5901cd65342360075dbb1f025c129c59621fea8070b800c83a6b  rarity/CONTRACT.md
c2feb2bcb871b401b7e6a2f4121a6f95435fae8d5b6feb515115851113b08684  rarity/specs/Lib.antt
HASHES
mkdir -p ordered/rarity
node rarity/reference.mjs | tee ordered/rarity/reference.json
cmp rarity/results/reference.json ordered/rarity/reference.json
sha256sum --strict -c rarity/grids.sha256
python3 -B rarity/model.py | tee ordered/rarity/model.json
cmp rarity/results/model.json ordered/rarity/model.json
python3 -B -u rarity/controls.py
