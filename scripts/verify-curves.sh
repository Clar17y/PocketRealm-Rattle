#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
sha256sum --strict -c <<'HASHES'
016a7c3b074d8c0f6b7ab244a36e1886310eb60200ad9e1c5d91d04a10982c50  curves/CONTRACT.md
677ef75475306b0db460d662c5fc51863b7b1776c6442be1b27ea2bb9837327c  curves/specs/Lib.antt
HASHES
mkdir -p ordered/{accuracy,exploration,curves}
cp exploration/results/routes.json ordered/exploration/routes.json
node accuracy/reference.mjs > ordered/accuracy/reference.json
node exploration/reference.mjs > ordered/exploration/reference.json
sha256sum --strict -c accuracy/grids.sha256
sha256sum --strict -c exploration/grids.sha256
python3 -B curves/history.py
node curves/reference.mjs | tee ordered/curves/reference.json
cmp curves/results/reference.json ordered/curves/reference.json
sha256sum --strict -c curves/grids.sha256
python3 -B curves/model.py | tee ordered/curves/model.json
cmp curves/results/model.json ordered/curves/model.json
python3 -B -u curves/controls.py
