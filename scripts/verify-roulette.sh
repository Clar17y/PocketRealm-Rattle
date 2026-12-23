#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
456788ff9a868284e359d3bd9a72babdb7435f578f4f0e21eaf29a67a55b2aa9  roulette/CONTRACT.md
00932b5a62ae784052db3272589da9541dc7ec057aa20c553f89b471568c47c0  roulette/specs/Lib.antt
HASHES
mkdir -p ordered/roulette
node roulette/routes.mjs > ordered/roulette/routes.json
cmp roulette/results/routes.json ordered/roulette/routes.json
node roulette/routes.mjs --late-placement > ordered/roulette/late.json
cmp ordered/roulette/routes.json ordered/roulette/late.json
node roulette/reference.mjs | tee ordered/roulette/reference.json
cmp roulette/results/reference.json ordered/roulette/reference.json
sha256sum --strict -c roulette/grids.sha256
python3 -B roulette/model.py | tee ordered/roulette/model.json
cmp roulette/results/model.json ordered/roulette/model.json
python3 -B -u roulette/controls.py
