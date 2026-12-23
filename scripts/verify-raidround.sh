#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
d7f3256d82c488e6e3e9f31dd33902e414b9b11b82bac587b05d6ab76d402a9c  raidround/CONTRACT.md
f24605eeec0f910a081e5aa46926e93ddbac2033fb65ff4d76d31ed625418ee2  raidround/specs/Lib.antt
HASHES
mkdir -p ordered/raidround
node raidround/reference.mjs > ordered/raidround/reference.json
cmp raidround/results/reference.json ordered/raidround/reference.json
sha256sum --strict -c raidround/grids.sha256
python3 -B raidround/model.py | tee ordered/raidround/model.json
cmp raidround/results/model.json ordered/raidround/model.json
python3 -B -u raidround/controls.py
python3 -B raidround/wire.py
