#!/usr/bin/env bash
# Run from any directory. Only the preparation of dependencies can use the network.
# SERVER_JOBS is the number of build steps at a time, 3 by default. One proof can use 12 threads and 20 GiB.
# SERVER_WORK names an existing folder. Its subfolder pocketrealm-verify keeps the work, so another run repeats only the
# proofs that a change touches. One run at a time can use it.
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
unset PYTHONOPTIMIZE PYTHONPATH PYTHONHOME NODE_OPTIONS NODE_PATH NODE_COMPILE_CACHE
export LC_ALL=C.UTF-8
server=online/server
out=$PWD/ordered/server
jobs=${SERVER_JOBS:-3}
client=(docker) box= temporary= container= image= earlier= built= programs= runtime= postgres= checks=
# In a kept folder this file says that the script has made it.
marker=made-by-verify-server
discard() {
    local path
    for path in "$@"; do
        # Bazel makes its results read-only. What a link leads to is not ours.
        if [[ -d $path && ! -L $path ]]; then chmod -R u+w -- "$path"; fi
        rm -rf -- "$path"
    done
}
cleanup() {
    # It may not exist yet, and Docker may have ended.
    if [[ -n $container ]]; then "${client[@]}" rm -v "$container" >/dev/null || true; fi
    if [[ -n $temporary ]]; then discard "$temporary"; fi
}
record() { python3 -B "$server/record.py" "$@"; }
closed() { python3 -B "$server/closed.py" "$@"; }

# The PostgreSQL tag can move, so logs of these steps begin with the ID of the image.
uses_postgres() { [[ $1 == @(trials|replay|bot|faults) ]]; }
postgres_image() {
    python3 -B -c 'from online.sandbox import PG_IMAGE, _run, local_docker
print(_run(*local_docker(), "image", "inspect", "--format", "{{.Id}}", PG_IMAGE))'
}
# The client and the context of the lab. Under WSL the name docker can lead to other ones.
lab_client() {
    local words
    words=$(python3 -B -c 'from online.sandbox import local_docker; print(*local_docker(), sep="\n")') || return
    mapfile -t client <<< "$words"
}

workplace() {
    if [[ -z ${SERVER_WORK:-} ]]; then
        temporary=$(mktemp -d "$out/work.XXXXXXXX")
        box=$temporary
        return
    fi
    box=$(realpath -e -- "$SERVER_WORK")/pocketrealm-verify
    [[ ! -L $box ]] || fail "$box is a link. Only a real folder can keep the work."
    mkdir -p -- "$box"
    # Programs of this run inherit the lock, so it holds until the last of them has ended.
    exec {lock}< "$box"
    flock -n "$lock" || fail "Another run is using $box."
    if [[ ! -f $box/$marker ]]; then
        [[ -z $(ls -A -- "$box") ]] || fail "$box has files, but not $marker, so this script has not made it."
        echo 'scripts/verify-server.sh made this folder. Each run deletes tree, run, bin, bazelisk and postgres in it.' \
            > "$box/$marker"
    fi
    discard "$box"/{tree,run,bin,bazelisk,postgres}
    # The record tells whether the build could use earlier results.
    if [[ -e $box/cache ]]; then earlier=1; fi
}

prepare() {
    [[ -z $box ]] || return 0
    source scripts/common.sh
    check_compiler
    check_node
    workplace
    tree=$box/tree
    mkdir -p "$tree" "$box/run/bin" "$box/bin"
    # A separate tree, without the caller's Git metadata, home or credentials.
    git ls-files -z -- ':!online/reference' ':!deps' ':!game' | tar -cf - --null -T - | tar -xf - -C "$tree"
    cp -R -- "${SERVER_REFERENCE:-online/reference}" "$tree/online/reference"
    # Untracked inputs must never be credited to a build that did not receive them.
    local staged
    staged=$(cd "$tree" && unset SERVER_REFERENCE && record inputs)
    [[ $staged == "$checks" ]] || fail 'The staged sources differ from the release inputs.'
    mkdir -p "$tree/deps"
    compiler=$(realpath deps/rattle)
    ln -s "$compiler" "$tree/deps/rattle"
    git init -q "$tree/game"
    git -C "$tree/game" fetch -q --depth=1 "$PWD/game" "$(git -C game rev-parse HEAD)"
    git -C "$tree/game" checkout -q --detach FETCH_HEAD
    cp -L "$(command -v node)" "$box/bin/node"
    # Fetch repositories before entering isolation. No compile, test or probe runs in this step.
    export BAZELISK_HOME="$box/bazelisk"
    local launcher
    launcher=$(command -v bazel)
    (cd "$tree" && "$launcher" --output_user_root="$box/cache" --batch --ignore_all_rc_files fetch \
        //realm/online/... //realm/storage/... //realm/foreign/... //realm/{api,friends,mail,pvp}/probe:probe)
    local real
    real=$(find "$box/bazelisk" -type f -name bazel -print -quit 2>/dev/null || true)
    cp -L "${real:-$launcher}" "$box/bin/real-bazel"
    cat > "$box/bin/bazel" <<END
#!/bin/bash
# Called as bazel --batch --ignore_all_rc_files COMMAND ...
dir=\$(dirname "\$0")
exec "\$dir/real-bazel" --output_user_root="\${dir%/*}/cache" "\${@:1:3}" --jobs=$jobs "\${@:4}"
END
    chmod 700 "$box/bin/bazel"
}

inside() {
    closed --build --work "$box" --read "$compiler" --env USER=player --env PATH="$box/bin:/usr/bin:/bin" \
        -- /bin/bash -ec 'cd tree && exec "$@"' bash "$@"
}

build() {
    [[ -z $built ]] || return 0
    local program begun=$SECONDS
    # A build that fails stays in the log of the step that needed it, with everything that is refused.
    inside bazel --batch --ignore_all_rc_files test --keep_going --test_output=errors --build_event_json_file="$box/tests.json" \
        --remote_download_regex='.*[.]verdict([.]axioms)?$' //realm/online/... //realm/storage/... //realm/foreign/... \
        //realm/{api,friends,mail,pvp}/probe:probe 2>&1 | tee "$log"
    bin=$tree/bazel-bin/realm
    for program in app/online app/standstill bot/discordbot bot/botstandstill; do
        test -x "$bin/online/$program" || fail "Missing program //realm/online/$program."
        cmp "$bin/online/$program" "$bin/online/$program.verdict"
        cp -L "$bin/online/$program" "$box/run/"
    done
    record prove "$box/tests.json" "$tree/bazel-bin" "$((SECONDS - begun))" "$earlier" > "$box/prove.json"
    programs=$(record programs "$box/prove.json")
    : > "$log"
    built=1
}

# No result may count for a program that it did not come from.
check_programs() {
    (cd "$box/run" && sha256sum --check --strict --quiet <<< "$programs") ||
        fail 'These are not the programs that were proved.'
}

prepare_trials() {
    [[ -z $postgres ]] || return 0
    mkdir "$box/postgres"
    # With a name of its own, cleanup finds the container even if Ctrl+C comes before the reply.
    container=$(mktemp -u pocketrealm-verify-XXXXXXXX)
    "${client[@]}" create --pull=never --network none --name "$container" "$image" >/dev/null
    "${client[@]}" export "$container" | tar --no-same-owner -xf - -C "$box/postgres" --exclude=dev
    "${client[@]}" rm -v "$container" >/dev/null
    container=
    mkdir -p "$box/postgres"/{dev,proc,tmp,run,var/lib/postgresql/data}
    # The checkout can have changed since the start.
    cp "$tree"/realm/online/{trial/*.{py,sql,rs},numbers.sql,raid_shop.sql,companions.sql,road_scenes.sql,template_parts.sql} \
        "$tree/$server"/{exercise.py,near.py,psql} \
        "$tree/online/postgres/validate.sql" "$box/run/"
    python3 -B -c 'from online.postgres.schema import bootstrap; from pathlib import Path
import sys
sys.stdout.buffer.write(bootstrap(Path("game")))' > "$box/run/schema.sql"
    cp -L "$bin/online/door/probe/probe" "$box/run/bin/door-probe"
    local rule file
    while read -r rule; do
        for file in "$tree/bazel-bin/${rule%/*}"/*; do
            # A kept folder can still hold the program of a target that has gone.
            if [[ -f $file && -x $file && ${file##*/} != *.* ]] && grep -qF "\"${file##*/}\"" "$rule"; then
                cp -L "$file" "$box/run/bin/"
            fi
        done
    done < <(find realm/online -path '*/trials/BUILD.bazel')
    # rustc in the PATH can be a launcher that needs the caller's home.
    local rust
    rust=$(realpath -- "$(rustc --print sysroot)")
    closed --build --work "$box" --read "$rust" -- "$rust/bin/rustc" --edition 2021 -O run/load.rs -o run/load
    postgres=1
}

trial() {
    check_programs
    printf 'Trial %s\n' "$*"
    closed --work "$box/run" --read "$tree/online" --postgres "$box/postgres" --setting jit=off --setting timezone=UTC \
        -- python3 -B exercise.py "$@" | tee -a "$log"
}

runtime_faults() {
    [[ -z $runtime ]] || return 0
    inside python3 -B online/server/controls.py runtime "$box/run"
    runtime=1
}

replay() {
    local code=0 mode=() lab=online.reference.lab
    check_programs
    case $1 in
        later-*) lab=online.reference.later.lab ;;
        draining|degraded) mode=(--server-env "REFERENCE_${1^^}=1") ;;
        pay-*|push-*|discord-*) mode=(--services --server-env APP_URL=http://127.0.0.1:3002) ;;
    esac
    # The lab hands its input on to a container, which would empty the caller's list of suites.
    # A summary on stderr must never split a large JSON row on stdout.
    # With RANKING_SECONDS=0 no ranking is answered from the result of an earlier request.
    (cd "$tree" && python3 -B -m "$lab" --game game --server "$box/run/standstill" \
        --server-env HOME=/nonexistent --server-env RESEND_API_KEY=re_local_fixture --server-env RANKING_SECONDS=0 \
        "${mode[@]}" replay "$@") < /dev/null > "$box/fields" 2> "$box/summary" || code=$?
    cat "$box/summary" "$box/fields" >> "$log"
    if (( code > 1 )); then tail -n 12 "$box/summary" >&2; exit "$code"; fi
    # The lab starts what the tag names.
    [[ $(postgres_image) == "$image" ]] || fail "PostgreSQL no longer has the image $image."
}

# What needs no build: the tests of the comparison, of this check and of the page about the original's tests, and the
# files that our own programs have written.
# The last step runs the tests of this check and of the page about the original's tests again, because they also read
# texts, which are no inputs.
step_sources() {
    local commit schema
    # The files of the checkout can be missing or changed, and it can stand at another commit.
    commit=$(python3 -B -c 'from online.postgres.schema import PINNED_COMMIT; print(PINNED_COMMIT)')
    schema=$(git -C game show "$commit:packages/database/prisma/schema.prisma")
    # The log keeps their output only when one of them fails.
    {
        local folder
        for folder in "$server" online/original_tests realm/online/{compare,tools}; do python3 -B -m unittest discover -s "$folder"; done
        python3 -B realm/online/tools/private.py --check
        python3 -B realm/online/tools/rows.py --check --schema /dev/stdin <<< "$schema"
    } 2>&1 | tee "$log"
    record sources > "$log"
}

step_prove() { cp "$box/prove.json" "$log"; }

step_compare() {
    local file probe arg
    record comparisons > "$box/commands"
    while read -r file probe arg; do
        inside node "realm/checks/$file.mjs" "$bin/$probe/probe/probe" ${arg:+"$arg"} | tee -a "$log"
    done < "$box/commands"
}

step_trials() {
    local args
    prepare_trials
    runtime_faults
    record trials > "$box/commands"
    while read -ra args; do
        printf 'BEGIN %s\n' "${args[*]}" >> "$log"
        trial "${args[@]}"
        printf 'PASS %s\n' "${args[*]}" >> "$log"
    done < "$box/commands"
}

wake_postgres() {
    # Docker Desktop stops its engine after five minutes without a container. Until the next one starts,
    # it finds no image by a digest.
    "${client[@]}" run --rm --pull=never --network none "$image" true
}

step_replay() {
    local suites
    record suites > "$box/suites"
    wake_postgres
    while read -ra suites; do replay "${suites[@]}"; done < "$box/suites"
}

step_bot() {
    local bot=$box/run/botstandstill
    wake_postgres
    # Without an explicit list the lab runs every case applicable to a native bot (all except redis-*).
    check_programs
    # A wire difference goes to stderr even when the summary on stdout reports zero exceptions.
    (cd "$tree" && python3 -B -m online.server.bot_replay --game game --bot "$bot" replay) < /dev/null 2>&1 | tee -a "$log"
    check_programs
    (cd "$tree" && python3 -B -m online.bot.pair --game game --bot "$bot" --server "$box/run/standstill" \
        --server-env HOME=/nonexistent --server-env RESEND_API_KEY=re_local_fixture --server-env RANKING_SECONDS=0 \
        --server-env APP_URL=http://127.0.0.1:3002 replay) < /dev/null 2>&1 | tee -a "$log"
    check_programs
    # The export of support tickets is a command of the server program. This suite starts no HTTP server.
    (cd "$tree" && python3 -B -m online.reference.lab --game game --server "$box/run/online" replay tickets) < /dev/null 2>&1 | tee -a "$log"
    [[ $(postgres_image) == "$image" ]] || fail "PostgreSQL no longer has the image $image."
}

step_faults() {
    prepare_trials
    runtime_faults
    inside python3 -B online/server/controls.py proof | tee -a "$log"
    trial faults.py check
    trial order
    trial letter
    trial settlement clean
    trial settlement twice
    trial settlement reverse
    trial settlement other_guild
    trial storm.py ./online players=40 seconds=2 seed=51 mutations
}

step_records() {
    python3 -B -m unittest discover -s "$server"
    python3 -B -m unittest discover -s online/original_tests
    record publish "$out"
    python3 -B "$server/check.py"
}

# Every run of a step keeps its own log. Only a run that passed gets a record, and the report counts all of them.
run() {
    local step=$1 number=1 result
    # A start that is refused is no run.
    if [[ $step != sources ]]; then prepare; fi
    while [[ -e $out/$step-$number.log ]]; do number=$((number + 1)); done
    log=$out/$step-$number.log
    # Another run can have taken the number just now.
    (set -o noclobber; : > "$log")
    if [[ $step != sources ]]; then build; fi
    if uses_postgres "$step"; then printf 'image %s\n%s\n' "$image" "$programs" > "$log"; fi
    "step_$step"
    result=$(record capture "$step" "$log" "$checks")
    # On a full disk half a record would count as one.
    printf '%s\n' "$result" > "${log%.log}.part"
    mv -- "${log%.log}".{part,json}
}

# test_script.py reads the functions above without starting a step.
[[ ${BASH_SOURCE[0]} == "$0" ]] || return 0
trap cleanup EXIT
if (( !$# )); then set -- sources prove compare trials replay bot faults records; fi
for step in "$@"; do
    if ! declare -F "step_$step" > /dev/null; then echo "Unknown step $step" >&2; exit 2; fi
    if [[ $step == bot && ! -f realm/online/bot/BUILD.bazel ]]; then
        echo 'The bot step needs discordbot and botstandstill from //realm/online/bot.' >&2
        exit 2
    fi
    # Known now, a missing image does not cost hours of proofs.
    if uses_postgres "$step" && ! { image=$(postgres_image) && lab_client; }; then
        echo "The step $step needs Docker with the image of PostgreSQL." >&2
        exit 2
    fi
done
checks=$(record inputs)
# Runs with other inputs belong to another release.
out=$out/${checks:0:16}
mkdir -p "$out"
for step in "$@"; do
    printf '\n== %s ==\n' "$step"
    if [[ $step == records ]]; then step_records; else run "$step"; fi
done
