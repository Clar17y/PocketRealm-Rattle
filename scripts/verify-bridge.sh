#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
4a7f6440b081bf02ecd04136893dfc7be59a844d96b8d7fb79d65785df34c781  bridge/CONTRACT.md
d9d521531e880880d96b82e1e445cb3783b2dce3a82456289b5c5ed347da91a4  bridge/specs/Lib.antt
HASHES
mkdir -p ordered/{duel,bridge}
node duel/reference.mjs > ordered/duel/reference.json
cmp duel/results/reference.json ordered/duel/reference.json
sha256sum --strict -c duel/grids.sha256
node --test bridge/client.test.mjs
python3 -B bridge/stage.py
python3 -B bridge/protocol.py ordered/bridge/{rattle,rust} > ordered/bridge/protocol.json
cmp bridge/results/protocol.json ordered/bridge/protocol.json
node bridge/integration.mjs ordered/bridge/{rattle,rust} > ordered/bridge/integration.json
cmp bridge/results/integration.json ordered/bridge/integration.json
python3 -B -u bridge/controls.py
