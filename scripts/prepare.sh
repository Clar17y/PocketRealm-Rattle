#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node

mkdir -p ordered
runner=(node measure/pocketrealm-baseline.mjs game)
"${runner[@]}" --summary | tee ordered/summary.json
"${runner[@]}" --inputs > ordered/inputs.tsv
"${runner[@]}" --expected > ordered/expected.tsv
python3 replay/project.py prepare ordered
check_grid
