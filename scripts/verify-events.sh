#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
ff69301127c7340bd6dedb023d541e7877914bafbe384bb797389bd62b480ae4  events/CONTRACT.md
cd88b5baa0c1eb5e4074b126654f1e8525013f424aab696d372f951a9d30ee51  events/specs/Lib.antt
HASHES
mkdir -p ordered/events
node events/reference.mjs | tee ordered/events/reference.json
cmp events/results/reference.json ordered/events/reference.json
sha256sum --strict -c events/grids.sha256
python3 -B events/model.py | tee ordered/events/model.json
cmp events/results/model.json ordered/events/model.json
python3 -B -u events/controls.py
