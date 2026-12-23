#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
adda82cfdf79b981ee4c2ab060497934a2002f7d8f61dcab9a77b1286972955c  participants/CONTRACT.md
2f12506d8c1dd46ba2fd1231d4afc79fb947ba39a07faac44cd9f17e22152f6f  participants/specs/Lib.antt
HASHES
mkdir -p ordered/participants
node participants/reference.mjs | tee ordered/participants/reference.json
cmp participants/results/reference.json ordered/participants/reference.json
sha256sum --strict -c participants/grids.sha256
python3 -B participants/model.py | tee ordered/participants/model.json
cmp participants/results/model.json ordered/participants/model.json
python3 -B -u participants/controls.py
python3 -B participants/wire.py
