#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
334e4743259d9cb67dd243601369075a081716ac3ad465edb2cddee5a7fe2d6e  rolls/CONTRACT.md
9efef12aaf0da40c891a7c325cfc44d7048948334b3e878ae21546dac7f1be50  rolls/specs/Lib.antt
HASHES
mkdir -p ordered/rolls
node rolls/reference.mjs | tee ordered/rolls/reference.json
cmp rolls/results/reference.json ordered/rolls/reference.json
sha256sum --strict -c rolls/grids.sha256
python3 -B rolls/model.py | tee ordered/rolls/model.json
cmp rolls/results/model.json ordered/rolls/model.json
python3 -B -u rolls/controls.py
