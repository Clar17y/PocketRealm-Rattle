#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
54ea9a651bcbce2cd7732ef4651b673f90b2be9bcbc4376d0fc0b4ca91bdfff9  bossround/CONTRACT.md
e6b36cbd1420ee0ea7e2788da97a6c0a8df15718a603bc9ce182a30039e67abc  bossround/specs/Lib.antt
HASHES
mkdir -p ordered/{boss,bossround}
node boss/reference.mjs > ordered/boss/reference.json
cmp boss/results/reference.json ordered/boss/reference.json
sha256sum --strict -c boss/grids.sha256
python3 -B boss/model.py > ordered/boss/model.json
cmp boss/results/model.json ordered/boss/model.json
cp ordered/boss/{round,potion,limits}.{in,expected} ordered/bossround/
node bossround/reference.mjs | tee ordered/bossround/reference.json
cmp bossround/results/reference.json ordered/bossround/reference.json
sha256sum --strict -c bossround/grids.sha256
python3 -B bossround/model.py | tee ordered/bossround/model.json
cmp bossround/results/model.json ordered/bossround/model.json
cp ordered/bossround/order.{in,expected} ordered/boss/
python3 -B -m unittest discover -s measure -p test_mutations.py
python3 -B -u bossround/controls.py
python3 -B bossround/wire.py
