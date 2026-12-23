#!/usr/bin/env bash
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_node
check_compiler
mkdir -p ordered/realm
out=ordered/realm
bash scripts/build-realm.sh | tee "$out/build.log"
bundle=$(sed -n 's/^Playable directory //p' "$out/build.log")
[[ -x "$bundle/pocketrealm" && -s "$bundle/assets/style.css" ]] || fail 'Missing application bundle.'
"${bazel_cmd[@]}" test --test_output=errors //realm/gate:revision_test //realm/http:localhttp_test \
    //realm/rest:camp_test //realm/save:localsave_test //realm/training:spar_test //realm/field:field_test //realm/workshop:workshop_test \
    //realm/wilds:wilds_test //realm/spoils:spoils_test
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' \
    //realm/save/probe:probe //realm/training/probe:probe //realm/wilds/probe:probe
for worker in bazel-bin/realm/{save,training,wilds}/probe/probe; do
    cmp "$worker" "$worker.verdict"
    [[ ! -e $worker.verdict.axioms && ! -L $worker.verdict.axioms ]] || fail 'Unexpected probe axioms.'
done
python3 -B realm/save/test_localsave.py --probe "$PWD/bazel-bin/realm/save/probe/probe"
python3 -B realm/checks/controls.py
python3 -B realm/checks/lifecycle.py "$bundle/pocketrealm" "$bundle/assets" > "$out/lifecycle.json"
node realm/checks/training.mjs > "$out/fights.json"
for report in lifecycle fights; do
    cmp "realm/results/$report.json" "$out/$report.json"
done
for report in compare field_compare upgrade; do
    python3 -B "realm/checks/$report.py" "$bundle/pocketrealm" "$bundle/assets" > "$out/$report.json"
    cmp "realm/field/results/$report.json" "$out/$report.json"
done
for report in work_compare work_restart; do
    python3 -B "realm/checks/$report.py" "$bundle/pocketrealm" "$bundle/assets" > "$out/$report.json"
    cmp "realm/workshop/results/$report.json" "$out/$report.json"
done
node realm/checks/wild_fights.mjs > "$out/wild_fights.json"
cmp realm/wilds/results/wild_fights.json "$out/wild_fights.json"
for report in hunt_compare hunt_restart; do
    python3 -B "realm/checks/$report.py" "$bundle/pocketrealm" "$bundle/assets" > "$out/$report.json"
    cmp "realm/wilds/results/$report.json" "$out/$report.json"
done
python3 -B -m unittest discover -s realm/wilds/results
python3 -B -m unittest discover -s measure -p test_mutations.py
python3 -B -m unittest discover -s realm/field/results
python3 -B -m unittest discover -s realm/workshop/results
printf 'PASS real application, saves, service outcomes and battle replays\n'
