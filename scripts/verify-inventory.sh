#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
dc5b5f8b3f4202477a8376c316e855b69c33f57591e305b8495e881c05f33760  inventory/CONTRACT.md
66ed2ab4f77c3a568c70c18de56d92cf024ca04ddfca78d0ab703b2a534de1af  inventory/specs/Lib.antt
HASHES
mkdir -p ordered/inventory
node inventory/reference.mjs | tee ordered/inventory/reference.json
sha256sum --strict -c inventory/grids.sha256
python3 -B -u inventory/verify.py
