#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
f5c9cd9730d3c5afd1f241ec7e32ed5eacf72cb2b3462c36166ceaa6d2a4f21b  rooms/CONTRACT.md
c95d8f47ec80ea9ab621b972fbf41e546fe15b789792f75d64f7bd88164934f4  rooms/specs/Lib.antt
HASHES
mkdir -p ordered/{rooms,expedition}
node expedition/reference.mjs > ordered/expedition/reference.json
cmp expedition/results/reference.json ordered/expedition/reference.json
sha256sum --strict -c expedition/grids.sha256
node rooms/reference.mjs | tee ordered/rooms/reference.json
cmp rooms/results/reference.json ordered/rooms/reference.json
sha256sum --strict -c rooms/grids.sha256
python3 -B rooms/model.py | tee ordered/rooms/model.json
cmp rooms/results/model.json ordered/rooms/model.json
python3 -B -u rooms/controls.py
python3 -B rooms/wire.py
