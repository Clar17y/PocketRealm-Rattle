#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
eec3f29449ab0fdbd81ed65d6d1438aa9600bf0aa775801953b7804b56872aff  healing/CONTRACT.md
0ea57c6fab4075fb590fb79e35f620b73267495170ee37a8d11f5b527799dd97  healing/specs/Lib.antt
HASHES
mkdir -p ordered/{healing,support}
node support/reference.mjs > ordered/support/reference.json
cmp support/results/reference.json ordered/support/reference.json
sha256sum --strict -c support/grids.sha256
node healing/reference.mjs | tee ordered/healing/reference.json
cmp healing/results/reference.json ordered/healing/reference.json
sha256sum --strict -c healing/grids.sha256
python3 -B healing/model.py | tee ordered/healing/model.json
cmp healing/results/model.json ordered/healing/model.json
python3 -B -u healing/controls.py
