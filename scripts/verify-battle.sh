#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
370c39e19a779968e9d88cd99e65522506abc7a1b6ea7aa7b8f2288b47dda321  battle/CONTRACT.md
9c40ba0127fa470309a36e4d45deaa3626150dbed591ab032d71e3778eca141a  battle/specs/Lib.antt
HASHES
mkdir -p ordered/{battle,duel}
node duel/reference.mjs > ordered/duel/reference.json
cmp duel/results/reference.json ordered/duel/reference.json
sha256sum --strict -c duel/grids.sha256
python3 -B duel/model.py > ordered/duel/model.json
cmp duel/results/model.json ordered/duel/model.json
cp ordered/duel/{battle,effect}.{in,expected} ordered/battle/
node battle/reference.mjs | tee ordered/battle/reference.json
cmp battle/results/reference.json ordered/battle/reference.json
sha256sum --strict -c battle/grids.sha256
python3 -B battle/model.py | tee ordered/battle/model.json
cmp battle/results/model.json ordered/battle/model.json
cp ordered/battle/threshold.{in,expected} ordered/duel/
python3 -B -u battle/controls.py
python3 -B battle/wire.py
