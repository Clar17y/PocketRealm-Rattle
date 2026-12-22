#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
1e6c5375fae5b5b7485ecb149b5c2f851cf48bbbdabe754ce70027891278bf77  sales/CONTRACT.md
6860da48f024bec3f4eb2409c58bf93d47fd6177b29c8b0ddfc5111f4d15fcdd  sales/specs/Lib.antt
HASHES
mkdir -p ordered/sales
node sales/reference.mjs | tee ordered/sales/reference.json
sha256sum --strict -c sales/grids.sha256
python3 -B sales/model.py | tee ordered/sales/model.json
python3 -B -u sales/verify.py
