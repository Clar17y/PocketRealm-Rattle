#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
5e8cc7cfde116233c7285a3bbba8909c36ae695921ccae33c258e3995ae279b1  rotation/CONTRACT.md
9cd7f7c8cad316886681a1712a4d344f48248c6f0ee6efd9afd058532056a451  rotation/specs/Lib.antt
HASHES
mkdir -p ordered/rotation
node rotation/reference.mjs | tee ordered/rotation/reference.json
cmp rotation/results/reference.json ordered/rotation/reference.json
sha256sum --strict -c rotation/grids.sha256
python3 -B rotation/model.py | tee ordered/rotation/model.json
cmp rotation/results/model.json ordered/rotation/model.json
python3 -B -u rotation/controls.py
python3 -B rotation/wire.py
