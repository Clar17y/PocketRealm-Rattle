#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
e731ad02d5ace342522cf7d3faf9821d43fe65843a44bf5ec981f922e94cae77  accuracy/CONTRACT.md
0e3547a145f9d01d5082c26b2a8ea91325dba47558851fd4217a8d53e13a2a2b  accuracy/specs/Lib.antt
HASHES
mkdir -p ordered/accuracy
node accuracy/reference.mjs | tee ordered/accuracy/reference.json
cmp accuracy/results/reference.json ordered/accuracy/reference.json
sha256sum --strict -c accuracy/grids.sha256
python3 -B accuracy/model.py | tee ordered/accuracy/model.json
cmp accuracy/results/model.json ordered/accuracy/model.json
python3 -B -u accuracy/controls.py
python3 -B accuracy/native.py > ordered/accuracy/native.json
cmp accuracy/results/native.json ordered/accuracy/native.json
node accuracy/boundaries.mjs ordered/accuracy/native.json
echo 'Reproduced native compatibility FAILURE. See ordered/accuracy/native.json.'
