#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/verify-turnbridge.sh"
turnbridge_preflight
build_turnbridge_worker
worker_hash=$(sha256sum "$RATTLE_TURN_WORKER")
worker_hash=${worker_hash%% *}

# Set TURNBRIDGE_CPUS to another CPU pair if 14,15 are unavailable.
for run in timing repeat; do
    output="ordered/turnbridge/$run.json"
    taskset -c "${TURNBRIDGE_CPUS:-14,15}" node turnbridge/benchmark.mjs > "$output"
    python3 -B turnbridge/timing.py "$output" | tee "ordered/turnbridge/$run.txt"
    grep -Fq " worker_sha256=$worker_hash " "ordered/turnbridge/$run.txt" ||
        fail "$run used a different worker from the verified build."
done
