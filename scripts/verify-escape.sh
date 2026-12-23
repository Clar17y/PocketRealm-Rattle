#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
7ab146f5ef73a5fb7e29e7ac6902ac0fead558a15c040fb27cb239e94995f17c  escape/CONTRACT.md
d9396cbb03edb165219996c268ffcafd66d8b2cf05e4ead1063f053b0ee0d04d  escape/specs/Lib.antt
HASHES
mkdir -p ordered/escape
node escape/reference.mjs | tee ordered/escape/reference.json
cmp escape/results/reference.json ordered/escape/reference.json
sha256sum --strict -c escape/grids.sha256
python3 -B escape/model.py | tee ordered/escape/model.json
cmp escape/results/model.json ordered/escape/model.json
python3 -B -u escape/controls.py
