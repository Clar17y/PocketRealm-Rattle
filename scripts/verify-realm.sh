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
# One entry per line, so that areas can be joined without a conflict.
tests=(
    //realm/salvage:salvage_area_test
    //realm/gate:revision_test
    //realm/http:localhttp_test
    //resources:resources_test
    //realm/rest:camp_test
    //realm/save:localsave_test
    //realm/training:spar_test
    //realm/field:field_test
    //realm/workshop:workshop_test
    //realm/wilds:wilds_test
    //realm/spoils:spoils_test
    //realm/trail:trail_test
    //realm/dens:dens_test
    //realm/finds:finds_test
    //realm/sitegate:sitegate_test
    //realm/rooms:chamber_test
    //realm/coffer:coffer_test
    //realm/kit:kit_test
    //realm/pack:pack_test
    //realm/app:pocketrealm_test
    //realm/atlas:atlas_test
    //realm/roster:roster_test
    //realm/land:land_test
    //realm/frontier:frontier_test
    //realm/harvest:harvest_test
    //realm/places:places_test
    //realm/relics:relics_test
    //realm/vault:vault_test
    //realm/arena:arena_test
    //realm/attributes:attributes_test
    //realm/fortune:fortune_test
    //realm/wardrobe:wardrobe_test
    //realm/outfit:outfit_test
    //realm/upkeep:upkeep_test
    //realm/styles:styles_test
    //realm/arrival:arrival_test
    //realm/talents:talents_test
    //realm/rotations:rotations_test
    //realm/shares:shares_test
    //realm/tactics:tactics_test
    //realm/artisan:artisan_test
    //realm/smith:smith_test
    //realm/forge:forge_test
    //realm/quests:quests_test
    //realm/tokens:tokens_test
    //realm/friends:friends_test
    //realm/badges:badges_test
    //realm/rewards:rewards_test
    //realm/gifts:gifts_test
    //realm/mail:mail_test
    //realm/standings:standings_test
    //realm/shop:shop_test
    //realm/casino:casino_test
    //realm/guilds:guilds_test
    //realm/guildworks:guildworks_test
    //realm/guildhall:guildhall_test
    //damage:damage_test
    //realm/encounters:encounters_test
    //realm/bossfight:bossfight_test
    //realm/bossloot:bossloot_test
    //realm/pvp:pvp_test
    //realm/raids:raids_test
    //realm/raidfight:raidfight_test
    //realm/digest:digest_test
    //realm/accounts:accounts_test
    //realm/vex:vex_test
    //realm/bestiary:bestiary_test
    //realm/worldevents:worldevents_test
    //realm/connections:connections_test
    //realm/siteplay:siteplay_test
    //realm/wiki:wiki_test
    //realm/tutorial:tutorial_test
    //realm/journeys:journeys_test
    //realm/chat:chat_test
    //realm/chat/words:chatwords_test
    //realm/seasons:seasons_test
    //realm/operations:operations_test
)
probes=(
    //realm/salvage/probe:probe
    //realm/save/probe:probe
    //realm/training/probe:probe
    //realm/wilds/probe:probe
    //realm/trail/probe:probe
    //realm/rooms/probe:probe
    //realm/kit/probe:probe
    //realm/pack/probe:probe
    //realm/atlas/probe:probe
    //realm/land/probe:probe
    //realm/frontier/probe:probe
    //realm/harvest/probe:probe
    //realm/places/probe:probe
    //realm/relics/probe:probe
    //realm/vault/probe:probe
    //realm/arena/probe:probe
    //realm/sitegate/probe:probe
    //realm/attributes/probe:probe
    //realm/duels/probe:probe
    //realm/formation/probe:probe
    //realm/fortune/probe:probe
    //realm/outfit/probe:probe
    //realm/upkeep/probe:probe
    //realm/arrival/probe:probe
    //realm/talents/probe:probe
    //realm/rotations/probe:probe
    //realm/shares/probe:probe
    //realm/tactics/probe:probe
    //realm/artisan/probe:probe
    //realm/smith/probe:probe
    //realm/forge/probe:probe
    //realm/quests/probe:probe
    //realm/tokens/probe:probe
    //realm/friends/probe:probe
    //realm/badges/probe:probe
    //realm/rewards/probe:probe
    //realm/gifts/probe:probe
    //realm/mail/probe:probe
    //realm/standings/probe:probe
    //realm/shop/probe:probe
    //realm/casino/probe:probe
    //realm/guilds/probe:probe
    //realm/guildworks/probe:probe
    //realm/guildhall/probe:probe
    //realm/encounters/probe:probe
    //realm/bossfight/probe:probe
    //realm/bossloot/probe:probe
    //realm/pvp/probe:probe
    //realm/raids/probe:probe
    //realm/raidfight/probe:probe
    //realm/digest/probe:probe
    //realm/accounts/probe:probe
    //realm/vex/probe:probe
    //realm/bestiary/probe:probe
    //realm/worldevents/probe:probe
    //realm/siteplay/probe:probe
    //realm/wiki/probe:probe
    //realm/tutorial/probe:probe
    //realm/journeys/probe:probe
    //realm/chat/probe:probe
    //realm/seasons/probe:probe
    //realm/operations/probe:probe
)
"${bazel_cmd[@]}" test --test_output=errors "${tests[@]}"
"${bazel_cmd[@]}" build --remote_download_regex='.*[.]verdict([.]axioms)?$' "${probes[@]}"
for probe in "${probes[@]}"; do
    worker=bazel-bin/${probe#//}
    worker=${worker/://}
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
check_campaign() {
    local area=$1 report
    shift
    for report in "$@"; do
        python3 -B "realm/checks/$report.py" "$bundle/pocketrealm" "$bundle/assets" > "$out/$report.json"
        cmp "realm/$area/results/$report.json" "$out/$report.json"
    done
    python3 -B -m unittest discover -s "realm/$area/results"
}
check_campaign field compare field_compare upgrade
check_campaign workshop work_compare work_restart
node realm/checks/wild_fights.mjs > "$out/wild_fights.json"
cmp realm/wilds/results/wild_fights.json "$out/wild_fights.json"
check_campaign wilds hunt_compare hunt_restart
compare_probe() {
    local area=$1 crate=$2 report=$3
    node "realm/checks/$report.mjs" "bazel-bin/realm/$crate/probe/probe" > "$out/$report.json"
    cmp "realm/$area/results/$report.json" "$out/$report.json"
}
check_probe() {
    local area=$1 report
    shift
    for report in "$@"; do compare_probe "$area" "$area" "$report"; done
}
check_probe trail trail_replay ambush_replay finds_replay
check_campaign trail journey_compare journey_restart
check_probe rooms room_replay coffer_replay
check_campaign rooms site_compare site_restart
check_probe kit kit_replay armed_replay
check_campaign kit gear_compare gear_restart
check_probe pack pack_replay
check_campaign pack pack_compare pack_restart
node realm/checks/roster.mjs
node realm/checks/relics.mjs
python3 -B -m unittest discover -s realm/checks -p "test_*.py"
for area in atlas land frontier harvest places relics; do
    compare_probe atlas "$area" "${area}_replay"
done
check_campaign atlas world_compare world_restart
node realm/checks/vault.mjs
compare_probe vault vault vault_replay
compare_probe vault arena arena_replay
compare_probe vault sitegate advance_replay
check_campaign vault vault_world vault_restart
for area in attributes duels formation fortune; do
    compare_probe attributes "$area" "${area}_replay"
done
check_campaign attributes build_compare build_restart
node realm/checks/wardrobe.mjs
compare_probe outfit outfit outfit_replay
compare_probe outfit upkeep upkeep_replay
compare_probe outfit duels loadout_replay
compare_probe outfit formation company_replay
compare_probe outfit harvest lucky_replay
check_campaign outfit outfit_compare outfit_restart
compare_probe styles duels styles_replay
compare_probe styles formation squad_replay
check_campaign styles kessa_compare styles_restart
check_probe arrival birth_replay
check_campaign arrival arrival_restart
node realm/checks/talents.mjs
check_probe talents lessons_replay
check_campaign talents talents_restart
node realm/checks/rotations.mjs
check_probe rotations choice_replay
check_campaign rotations rotations_restart
node realm/checks/tactics_data.mjs
check_probe tactics tactics_replay
node realm/checks/fightlog_replay.mjs bazel-bin/realm/tactics/probe/probe bazel-bin/realm/pvp/probe/probe > "$out/fightlog_replay.json"
cmp realm/tactics/results/fightlog_replay.json "$out/fightlog_replay.json"
compare_probe tactics shares shares_replay
python3 -B realm/checks/tactics_restart.py --reference-only --game game > "$out/hunt-plans.json"
cmp realm/tactics/results/hunt-plans.json "$out/hunt-plans.json"
check_campaign tactics tactics_restart
node realm/checks/artisan.mjs
check_probe artisan produce_replay
compare_probe artisan tactics phials_replay
check_campaign artisan artisan_restart
check_probe smith smith_replay
check_campaign smith smith_restart
compare_probe ambushes tactics patrol_replay
check_campaign ambushes patrol_restart patrol_varied
check_probe forge forge_replay
check_campaign forge forge_restart
node realm/checks/quest_data.mjs
check_probe quests quest_replay quest_calendar
check_campaign quests
node realm/checks/token_data.mjs
check_probe tokens token_replay
check_campaign tokens
check_probe friends friend_replay
check_campaign friends friend_restart
node realm/checks/badge_data.mjs
check_probe salvage salvage_replay
check_campaign salvage salvage_restart
check_probe badges badge_replay
check_campaign badges
check_campaign rewards reward_restart
check_probe gifts gift_replay
check_campaign gifts gift_restart
check_probe mail mail_replay
check_campaign mail mail_restart mail_stress
check_probe siteplay siteplay_replay
check_campaign siteplay siteplay_restart
check_probe standings rank_replay
check_campaign standings
check_probe shop shop_replay
check_campaign shop shop_restart
check_probe casino casino_replay casino_goals_replay
# The casino added two kinds of quests to the daily pool, so later boards differ from
# the ones that the quests and the token shop were released with.
check_campaign casino casino_restart quest_restart token_restart
check_probe guilds guild_replay
compare_probe guilds guildworks guildworks_replay
compare_probe guilds guildhall guildhall_replay
compare_probe guilds tactics guild_fight_replay
compare_probe guilds harvest guild_gather_replay
check_campaign guilds guild_restart guild_stress
check_probe encounters encounter_replay
compare_probe encounters bossloot bossloot_replay
check_campaign encounters boss_stress
compare_probe accounts digest digest_replay
check_probe accounts account_replay
check_campaign accounts
check_probe vex vex_replay vex_outfit
compare_probe vex forge vex_forge
# These two cover the health that Vex's goods add since their first release.
compare_probe vex rewards reward_replay
compare_probe vex bossfight bossfight_replay
check_campaign vex
check_probe bestiary bestiary_replay
check_campaign bestiary bestiary_restart
node realm/checks/event_data.mjs
check_probe worldevents event_replay event_effects
check_campaign worldevents
check_campaign connections connection_stress
check_probe pvp pvp_replay
check_campaign pvp
compare_probe rematches siteplay training_replay
check_campaign rematches training_restart
check_probe raids raid_replay
node realm/checks/raidfight_data.mjs
node realm/checks/raid_art.mjs
compare_probe raids raidfight raidfight_replay
check_campaign raids raid_restart raid_campaign
check_probe wiki wiki_replay
check_campaign wiki wiki_read lore_read
check_probe tutorial tutorial_replay
check_campaign tutorial tutorial_restart
check_probe journeys focus_replay
check_campaign journeys focus_restart
check_probe seasons season_replay
check_campaign seasons
node realm/checks/people_data.mjs
check_probe chat chat_replay
# Chat adds dialogue to the first journey and announcements to the shared files.
check_campaign chat chat_restart account_restart boss_restart pvp_restart rank_restart event_restart season_restart arrival_compare vex_restart
check_probe operations operations_replay
# A reward that adds no turns leaves the time at which the bank was full, so the achievement campaign expects other saves.
check_campaign operations operations_restart desk_restart badge_restart
python3 -B -m unittest discover -s measure -p test_mutations.py
printf 'PASS real application, saves, service outcomes and battle replays\n'
