#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
df6cca11ff306d09f958b685835bc05fdb653e2294bc856740e5079ef42b4a62  numerals/CONTRACT.md
8a4496ee2b3e8f4d009b7c37a27114c54ef7e4c507a9a6982ccc18c3f0be8850  numerals/specs/Lib.antt
363600968f19e58a73910e07c59a6546bd987de3c95f74fc03e1fae20b03a639  bets/CONTRACT.md
d115d20948cab0a2b07f67e586f86f99f22b4497f8bfc15cc14954e48752ffb5  bets/specs/Lib.antt
HASHES
mkdir -p ordered/bets
node bets/reference.mjs | tee ordered/bets/reference.json
cmp bets/results/reference.json ordered/bets/reference.json
sha256sum --strict -c bets/grids.sha256
python3 -B bets/model.py | tee ordered/bets/model.json
cmp bets/results/model.json ordered/bets/model.json
python3 -B -u bets/controls.py
python3 -B bets/wire.py
