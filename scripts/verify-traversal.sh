#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
b25876dbf92ed4fd07201ec0cc76b10299714d87866b5912317ea69686bc9b35  traversal/CONTRACT.md
333ee12b3de91e557d02bcccd212212e9940585a8e53e09661611d994a4e2206  traversal/specs/Lib.antt
HASHES
mkdir -p ordered/{traversal,exploration}
cp exploration/results/routes.json ordered/exploration/routes.json
node exploration/reference.mjs > ordered/exploration/reference.json
sha256sum --strict -c exploration/grids.sha256
node traversal/reference.mjs | tee ordered/traversal/reference.json
cmp traversal/results/reference.json ordered/traversal/reference.json
sha256sum --strict -c traversal/grids.sha256
python3 -B traversal/model.py | tee ordered/traversal/model.json
cmp traversal/results/model.json ordered/traversal/model.json
python3 -B -u traversal/controls.py
python3 -B traversal/padding.py
