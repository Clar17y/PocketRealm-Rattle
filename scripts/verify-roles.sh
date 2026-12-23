#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
ef009d6aac7e2b93585bcf7a9ef99f56f848f8b3be410ce79366a8a173ba0367  roles/CONTRACT.md
85959829e9a0a4e999d657d4bf1a70c461b937ae88f4f1576741d5f7594b0159  roles/specs/Lib.antt
HASHES
mkdir -p ordered/roles
node roles/reference.mjs | tee ordered/roles/reference.json
cmp roles/results/reference.json ordered/roles/reference.json
sha256sum --strict -c roles/grids.sha256
python3 -B roles/model.py | tee ordered/roles/model.json
cmp roles/results/model.json ordered/roles/model.json
python3 -B -u roles/controls.py
