#!/usr/bin/env bash
# Optional first argument points to node_modules with the pinned esbuild.
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
mkdir -p ordered/raid
node raid/bundle.mjs game "${1:-game/node_modules}" ordered/raid
node raid/reference.mjs | tee ordered/raid/reference.json
sha256sum --strict -c raid/grids.sha256
python3 -B raid/model.py | tee ordered/raid/model.json
