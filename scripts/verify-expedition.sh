#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
6ca99b3eff49b12c7303d63021812957f694fe4484a1b0044f365d850ee05f66  expedition/CONTRACT.md
6b9a03aa338274cd76925aa98a01d836d9ad8804d84b51c60a3c18833cf95333  expedition/specs/Lib.antt
HASHES
mkdir -p ordered/expedition
node expedition/routes.mjs > ordered/expedition/routes.json
cmp expedition/results/routes.json ordered/expedition/routes.json
node expedition/reference.mjs | tee ordered/expedition/reference.json
cmp expedition/results/reference.json ordered/expedition/reference.json
sha256sum --strict -c expedition/grids.sha256
python3 -B expedition/model.py | tee ordered/expedition/model.json
cmp expedition/results/model.json ordered/expedition/model.json
python3 -B -u expedition/controls.py
