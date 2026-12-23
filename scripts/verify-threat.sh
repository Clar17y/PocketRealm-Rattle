#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
6ad2391d43a94e3e0aa3837c353a0a2539a3a6c9fbcbedb82364da03b4ab280d  threat/CONTRACT.md
45ca58c3354c5327bc7f1c399c77670322489d96012051d8ffaa1f286fa60c4c  threat/specs/Lib.antt
HASHES
mkdir -p ordered/threat
node threat/reference.mjs | tee ordered/threat/reference.json
cmp threat/results/reference.json ordered/threat/reference.json
sha256sum --strict -c threat/grids.sha256
python3 -B threat/model.py | tee ordered/threat/model.json
cmp threat/results/model.json ordered/threat/model.json
python3 -B -u threat/controls.py
