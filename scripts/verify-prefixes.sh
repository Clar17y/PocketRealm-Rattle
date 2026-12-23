#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
267b1f9a5a2a38d7b0ea5d3af3a528de44d302aab57966c9a9e524f407b0ddea  prefixes/CONTRACT.md
8d1a0a98da193105469c14c100412da7eb2ff1b58c1d818c8578f64a94ef4ab1  prefixes/specs/Lib.antt
HASHES
mkdir -p ordered/prefixes
node prefixes/reference.mjs | tee ordered/prefixes/reference.json
cmp prefixes/results/reference.json ordered/prefixes/reference.json
sha256sum --strict -c prefixes/grids.sha256
python3 -B prefixes/model.py | tee ordered/prefixes/model.json
cmp prefixes/results/model.json ordered/prefixes/model.json
python3 -B -u prefixes/controls.py
