#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
32d373a553f704f937f6e621216ff471957800fbff6b2926198e85a89df958ce  spellbook/CONTRACT.md
00aa0313b8a19f2ed3401aadda07f218a3c746e2adfb5f9de5dfadc933b70386  spellbook/specs/Lib.antt
HASHES
mkdir -p ordered/spellbook
node spellbook/reference.mjs | tee ordered/spellbook/reference.json
cmp spellbook/results/reference.json ordered/spellbook/reference.json
sha256sum --strict -c spellbook/grids.sha256
python3 -B spellbook/model.py | tee ordered/spellbook/model.json
cmp spellbook/results/model.json ordered/spellbook/model.json
python3 -B -u spellbook/controls.py
python3 -B spellbook/wire.py
