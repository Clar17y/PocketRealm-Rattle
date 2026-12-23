#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
cb68ec7d35458163f414d2ad019648b379079593b5175831919b2e04316efdbc  boss/CONTRACT.md
843fef3acd27e7d777a8b250d766a7fb5c4bf87c3ae29ec7572654b082fa46ed  boss/specs/Lib.antt
HASHES
mkdir -p ordered/boss
node boss/routes.mjs > ordered/boss/routes.json
cmp boss/results/routes.json ordered/boss/routes.json
node boss/reference.mjs | tee ordered/boss/reference.json
cmp boss/results/reference.json ordered/boss/reference.json
sha256sum --strict -c boss/grids.sha256
python3 -B boss/model.py | tee ordered/boss/model.json
cmp boss/results/model.json ordered/boss/model.json
python3 -B -u boss/controls.py
