#!/usr/bin/env bash
# Run from a Linux checkout after scripts/prepare.sh and scripts/verify-regeneration.sh.
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
check_node
check_compiler
check_regeneration
command -v rustc >/dev/null || fail 'The conventional native control requires rustc.'
python3 -B -u measure/regeneration.py
