#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
3db89a0cb06d95d1009c4ff88f4522f874669b246a668cfa64cfd1fce96fe636  progression/CONTRACT.md
75e3f339702ae60520887aa4a32154142dc2f0069a370764e6414bc7f6ec5e62  progression/specs/Lib.antt
HASHES
mkdir -p ordered/progression
node progression/reference.mjs | tee ordered/progression/reference.json
cmp progression/results/reference.json ordered/progression/reference.json
sha256sum --strict -c progression/grids.sha256
python3 -B progression/model.py | tee ordered/progression/model.json
cmp progression/results/model.json ordered/progression/model.json
python3 -B -u progression/controls.py
