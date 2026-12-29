#!/usr/bin/env bash
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
check_node
check_compiler
unset PYTHONOPTIMIZE
python3 -B -c 'import crypt' || fail 'Use Python with crypt and a bcrypt-capable system crypt library.'

areas=(json api jwt bcrypt base64 sha frames packets)
tests=()
probes=()
for area in "${areas[@]}"; do
    tests+=("//realm/$area:${area}_test")
    probes+=("//realm/$area/probe:probe")
done
# The programs of the tests are compared with their verdicts below, also when the tests come from a cache.
download='--remote_download_regex=.*(_harness|[.]verdict([.]axioms)?)$'
"${bazel_cmd[@]}" test "$download" --test_output=errors "${tests[@]}"
"${bazel_cmd[@]}" build "$download" "${probes[@]}"

out=ordered/online
mkdir -p "$out"
shopt -s nullglob globstar
for area in "${areas[@]}"; do
    dir=bazel-bin/realm/$area
    for file in "$dir"/**/*.verdict.axioms; do fail "Unexpected axioms in $file"; done
    for file in "$dir"/**/*.verdict; do cmp "${file%.verdict}" "$file"; done
    programs=("$dir"/*_harness)
    (( ${#programs[@]} )) || fail "Missing test programs for $area"
    for file in "${programs[@]}" "$dir/probe/probe"; do
        [[ -x $file && -f $file.verdict ]] || fail "Missing checked program $file"
    done
done

compare() {
    local name=$1
    shift
    "$@" | python3 -B online/base/record.py "$name" > "$out/$name.json"
    cmp "online/base/results/$name.json" "$out/$name.json"
    printf 'Matched %s\n' "$name"
}

node --test realm/checks/live_compare.test.mjs
compare pi_words node realm/checks/pi_words.mjs
for area in "${areas[@]}"; do
    probe="bazel-bin/realm/$area/probe/probe"
    case $area in
        api) compare api node realm/checks/api_replay.mjs "$probe" online/reference/recordings ;;
        json) compare json node realm/checks/json_replay.mjs "$probe" 4000 ;;
        bcrypt) compare bcrypt python3 -B realm/checks/bcrypt_replay.py "$probe" ;;
        *) compare "$area" node "realm/checks/${area}_replay.mjs" "$probe" ;;
    esac
done

python3 -B online/base/controls.py "${areas[@]}"
python3 -B online/base/check.py
python3 -B -m unittest discover -s online/base
