#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
d5701cfce0c63020079c06671530ae1a0137d856e14638d2f350b62ec1b52a5f  accrual/CONTRACT.md
3e2643584e0855a0917861991a1735dcbc6ec8cce0b2d9091cd1bc06dc989774  accrual/specs/Lib.antt
HASHES
mkdir -p ordered/accrual
node accrual/reference.mjs | tee ordered/accrual/reference.json
cmp accrual/results/reference.json ordered/accrual/reference.json
sha256sum --strict -c accrual/grids.sha256
python3 -B accrual/model.py | tee ordered/accrual/model.json
cmp accrual/results/model.json ordered/accrual/model.json
python3 -B -u accrual/controls.py
