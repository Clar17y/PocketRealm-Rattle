#!/usr/bin/env bash
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_compiler
out=ordered/realm
mkdir -p "$out"
bash scripts/build-realm.sh | tee "$out/build.log"
bundle=$(sed -n 's/^Playable directory //p' "$out/build.log")
for run in timing repeat; do
    taskset -c "${REALM_CPUS:-14,15}" python3 -B realm/checks/bench.py \
        bazel-bin/realm/app/pocketrealm "$bundle/assets" > "$out/$run.json"
done
python3 -B realm/results/check.py --timings "$out"
mkdir -p "$out/field"
for run in timing repeat; do
    taskset -c "${REALM_CPUS:-14,15}" python3 -B realm/checks/field_bench.py \
        bazel-bin/realm/app/pocketrealm "$bundle/assets" > "$out/field/$run.json"
done
python3 -B realm/field/results/check.py --timings "$out/field"
mkdir -p "$out/workshop"
for run in timing repeat; do
    taskset -c "${REALM_CPUS:-14,15}" python3 -B realm/checks/work_bench.py \
        bazel-bin/realm/app/pocketrealm "$bundle/assets" > "$out/workshop/$run.json"
done
python3 -B realm/workshop/results/check.py --timings "$out/workshop"
mkdir -p "$out/wilds"
for run in timing repeat; do
    taskset -c "${REALM_CPUS:-14,15}" python3 -B realm/checks/hunt_bench.py \
        bazel-bin/realm/app/pocketrealm "$bundle/assets" > "$out/wilds/$run.json"
done
python3 -B realm/wilds/results/check.py --timings "$out/wilds"
