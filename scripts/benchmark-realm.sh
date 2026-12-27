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
measure_campaign() {
    local area=$1 driver=$2 run
    mkdir -p "$out/$area"
    for run in timing repeat; do
        taskset -c "${REALM_CPUS:-14,15}" python3 -B "realm/checks/$driver.py" \
            bazel-bin/realm/app/pocketrealm "$bundle/assets" > "$out/$area/$run.json"
    done
    python3 -B "realm/$area/results/check.py" --timings "$out/$area"
}
measure_campaign field field_bench
measure_campaign workshop work_bench
measure_campaign wilds hunt_bench
measure_campaign trail journey_bench
measure_campaign rooms site_bench
measure_campaign kit gear_bench
measure_campaign pack pack_bench
measure_campaign atlas world_bench
measure_campaign vault vault_bench
measure_campaign attributes attribute_bench
measure_campaign outfit outfit_bench
measure_campaign styles styles_bench
measure_campaign arrival arrival_bench
measure_campaign talents talents_bench
measure_campaign rotations rotations_bench
measure_campaign tactics tactics_bench
measure_campaign artisan artisan_bench
measure_campaign smith smith_bench
measure_campaign ambushes ambushes_bench
measure_campaign forge forge_bench
# quests_bench expects the daily quests from before the casino, so it can't measure this game.
measure_campaign tokens tokens_bench
measure_campaign friends friends_bench
measure_campaign badges badges_bench
measure_campaign rewards rewards_bench
measure_campaign gifts gifts_bench
measure_campaign mail mail_bench
measure_campaign standings standings_bench
measure_campaign encounters boss_bench
measure_campaign casino casino_bench
measure_campaign accounts account_bench
measure_campaign vex vex_bench
measure_campaign worldevents event_bench
measure_campaign pvp pvp_bench
measure_campaign siteplay siteplay_bench
measure_campaign guilds guild_bench
measure_campaign raids raid_bench
measure_campaign seasons season_bench
