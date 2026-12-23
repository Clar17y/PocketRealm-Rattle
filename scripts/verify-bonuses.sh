#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
97da5efa24d0c7a15260249c4b833313a8fb86c259fefcccfcf3fc8c4eb14169  bonuses/CONTRACT.md
276b3593bedb07a012d1ea642f43ce561416cfcec2f006e2904544a0785c4de1  bonuses/specs/Lib.antt
HASHES
mkdir -p ordered/bonuses
node bonuses/reference.mjs | tee ordered/bonuses/reference.json
cmp bonuses/results/reference.json ordered/bonuses/reference.json
sha256sum --strict -c bonuses/grids.sha256
python3 -B bonuses/model.py | tee ordered/bonuses/model.json
cmp bonuses/results/model.json ordered/bonuses/model.json
python3 -B -u bonuses/controls.py
