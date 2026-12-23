#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
03d48ebc2a978bdcc6eba201b45e18a0dd2543b6dfc242661d613d9b822253f7  spawns/CONTRACT.md
fbf5cf5a89b4654a108ca12a3bcaa1ecb75496e1799cd5ffd19ff887e022153e  spawns/specs/Lib.antt
HASHES
mkdir -p ordered/spawns
node spawns/routes.mjs > ordered/spawns/routes.json
cmp spawns/results/routes.json ordered/spawns/routes.json
node spawns/reference.mjs | tee ordered/spawns/reference.json
cmp spawns/results/reference.json ordered/spawns/reference.json
sha256sum --strict -c spawns/grids.sha256
python3 -B spawns/model.py | tee ordered/spawns/model.json
cmp spawns/results/model.json ordered/spawns/model.json
python3 -B -u spawns/controls.py
