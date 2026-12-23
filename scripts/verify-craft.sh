#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
ef288d5091dc55d90407497748e6b0272b5d1e1b8b57384dd383aaf1b751428d  craft/CONTRACT.md
e48e272537ab6e39f5cc2b0e2176b48adc481095604ab853f2a6463035983100  craft/specs/Lib.antt
HASHES
mkdir -p ordered/craft
node craft/reference.mjs | tee ordered/craft/reference.json
cmp craft/results/reference.json ordered/craft/reference.json
sha256sum --strict -c craft/grids.sha256
python3 -B craft/model.py | tee ordered/craft/model.json
cmp craft/results/model.json ordered/craft/model.json
python3 -B -u craft/controls.py
