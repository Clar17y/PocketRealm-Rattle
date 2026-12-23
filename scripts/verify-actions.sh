#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
14b2304d3a57b98006fbd93c2ee8260e9c78ad11af8bdadc00c0882b45910ba3  actions/CONTRACT.md
8c6ba87c2fd045e1a51f9e9cf63e66b4d6521c4407da42ce3dda388e4b2dd2c2  actions/specs/Lib.antt
HASHES
mkdir -p ordered/actions
node actions/reference.mjs | tee ordered/actions/reference.json
cmp actions/results/reference.json ordered/actions/reference.json
sha256sum --strict -c actions/grids.sha256
python3 -B actions/model.py | tee ordered/actions/model.json
cmp actions/results/model.json ordered/actions/model.json
python3 -B -u actions/controls.py
