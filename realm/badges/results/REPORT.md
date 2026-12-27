# Why the first gathering achievement appears last

A new adventurer mined six copper and gathered three oak. The overview showed **Harvester, 9 / 100**. The detailed list also contained **Prospector, 9 / 10**, at the bottom. Gathering one more log unlocked Prospector. The overview still showed Harvester.

This is how the [original chain helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/utils/achievementChains.ts) orders the entries. When a tier number exists, the helper sorts by it. Otherwise it uses the threshold. Prospector has a threshold of ten and no explicit tier. Its neighbors have tiers two, three and four. The result puts the ten-gather goal after the thousand-gather goal.

We kept that order. On a 360-pixel browser viewport the ten-gather notice led back to Achievements. The player could follow **View all tiers** to see 10 / 10 and read the lore. Two more actions moved Harvester to 12 / 100, while Prospector stayed at 10 / 10. The character had 64,440 turns and exactly one unlocked achievement. The 931-byte save matched the independent projection. This browser session has no checked-in record.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Catalogue](../src/data.rt) · [Decisions](../src/lib.rt) · [Progress](../../app/src/badge_events.rt) · [Persistence](../../app/src/honors.rt) · [Build record](build.json)

## Checking a milestone is a separate operation

The [original services](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts) distinguish an updated statistic from the event that asks to check it. The native application also separates those operations. It reads the actual accepted action and relevant report once, groups subscriptions and checks the corresponding definitions in catalogue order. Reopening a past battle cannot repeat its rewards. An upgrade that produces a legendary piece does not by itself make the player a legendary crafter.

Activation retains information the campaign still has, including saved kills, known places and current levels. Missing aggregate history starts at zero. Earlier files can combine sightings from failed trips and direct battles. The migration uses confirmed prefix information and the retained reports. It cannot recover every older encounter date or reason for a sighting. A later qualifying action can check an existing total. Activation cannot invent a past unlock.

Some existing totals never get that check. The original looks at fully explored zones only when an expedition completes one. It looks at character level only when a direct hunt win, gathering or crafting raises it. A level gained on an expedition, on the road or inside a site is not checked until one of those raises the level again. The original has no tracking switch, so a new player there is checked from the first action. A local character can start tracking with those goals already met. If all nine wild zones are complete before tracking starts, the three achievements for them stay locked. Any level achievement still locked also stays locked if the character was already at level 100 when tracking started, or reaches 100 any other way. We kept the original events and say so in the [guide](../README.md#older-saves). The help inside the game has said so since the [family gear release](../../gifts/results/REPORT.md#checking-the-merged-release).

The catalogue has 59 chains. It uses 55 numeric metrics. At its first release the local game counted metrics 0–13 and the nineteen families. Metric 14, recipes learned, showed its progress too, but no local action checked it. [World bosses](../../encounters/results/REPORT.md) have since added metric 17 and a check of metric 14, and the [casino](../../casino/results/REPORT.md#goals-quests-and-rankings) added metrics 24–27. [Guilds](../../guilds/README.md), the [Arena](../../pvp/README.md), [salvage](../../salvage/README.md), the [guide](../../tutorial/README.md) for new players and the [weekly crowns](../../seasons/README.md#weekly-crowns) followed with the metrics 16, 18–23 and 28–35. This does not establish that every threshold is reachable. Metric 15, legendary items made by hand, never grows, because an epic item is the best that a craft can give, in the original too. Nothing in the local game counts toward the linked account. The Champion title comes with Champion time, which the [host](../../operations/README.md) of a private group gives.

## What we checked

| Recorded check | Coverage |
|---|---|
| [Original decisions](badge_replay.json) | 3,526 comparisons, 155 definitions, 55 metrics and 150 distinct metric thresholds |
| [Titles and prizes](badge_replay.json) | 107 titles, 52 reward definitions and 3 secrets |
| [Saved campaigns](badge_restart.json) | 2 new characters and 7 supplied starts, 32 writes and 32 damaged records |
| [Earlier character path](arrival_compare.json) | 16 saved snapshots |

The [original fixture](../../checks/badge-reference.mjs) and [probe comparison](../../checks/badge_replay.mjs) checked 158 definition commands, 922 progress calculations, 468 claims, 468 title operations, 954 event checks and 556 chain results. The comparator rejected 28 deliberately changed answers. A description of a reward in this comparison does not imply the game can pay it.

The fixture runs the original definitions, chain helper, stat service and achievement service on modeled database totals. It does not run the original routes, which decide what each action checks. We transcribed that list by hand, and the independent plans use the same reading. During review we compared it again with every call to `trackAchievements`, `checkAchievements` and `incrementStats` for the actions this game has, and found no difference. No program checks it.

The [independent plans](../../checks/badge-plans.mjs) and [HTTP campaigns](../../checks/badge_restart.py) cover one tracked creation, one later opt-in, older saves, capped and clipped claims, duplicate operations and prestige purchases. The supplied profiles contribute 248 objectives. They accelerate access to edge cases. The browser gathering example above used a new character and ordinary game actions.

Of the 155 definitions, 103 have no point, turn or item payout. A title can accompany an achievement independently. The 52 payout definitions comprise 32 attribute rewards, one turn award and nineteen family items. Only the turn award is payable in this release. The other rewards stay visibly unclaimed. The original service can mark a rewardless claim consumed. The local game refuses to mark an undelivered benefit collected.

## Saved titles and turns

The [record](../../app/src/honors.rt) binds the unlock time, claim marker, active title and sparse sighting data to the character. A valid title must already belong to that character. The two prestige products cost 500 and 1,000 tokens. Each purchase records permanent ownership and the associated lifetime debit without changing the active title.

Discovering three zones can unlock Wanderer. Its 1,000-turn reward applies the original bank limit. A full bank gains zero, and claiming still uses the award. The tests include a partial refund and a bank already at capacity. The screen shows available room before the player confirms.

## Proof coverage and corrections

The native checks include named obligations for bounded progress, threshold decisions, pending-reward priority, eligibility, title selection and prestige mapping. Complete catalogue generation, event routing, visibility, recovery and the disk transaction still need empirical checks. All fourteen new deliberate faults failed verification with concrete examples. The checker also refused 56 altered copies of those diagnostics. That count comes from the verification log, which is not checked in. A fixture initially expected a styled response for a missing route. The server actually returns a plain 404. The test now checks the exact status and body, separately from an unavailable product.

Simplify removed repeated definition lookups for existing unlocks, shared the reward predicate and counted the overview from entries already on the page. It also shared the empty counters and prestige identifiers. These are source changes. The measurements do not isolate their performance effect.

## Build cost

The final game build took 574.74 seconds and reached 6,530,836 KiB. All 602 tests across 45 targets passed, including 211 application tests. The 2,514,376-byte binary matched its verification output with no outstanding axiom file. The [manifest](build.json) binds 758 inputs and the three observations above.

The [full verification script](../../../scripts/verify-realm.sh) took 6,522.56 seconds and reached 1,579,540 KiB. It rejected all 306 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used the existing compiler and a shared cache. Other verification could run at the same time. Separate workers handled the native rules, game events, renderer, comparisons, saved campaigns and benchmark. Build cost excludes that development and inspection time.

## The tenth gather

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/badges_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| First achievements (ms) | 128 | 0.4625 | 0.5844 | 0.4676 | 0.5611 |
| Forest Edge (ms) | 128 | 0.3897 | 0.4794 | 0.3887 | 0.4563 |
| Mine six copper (ms) | 128 | 3.5382 | 4.0345 | 3.5114 | 3.8293 |
| Gather three oak (ms) | 128 | 3.3756 | 3.6487 | 3.3432 | 3.6375 |
| Nine gathers (ms) | 128 | 0.3903 | 0.5658 | 0.3824 | 0.4697 |
| Earn Prospector (ms) | 128 | 3.3712 | 3.6554 | 3.3514 | 3.7312 |
| Updated achievements (ms) | 128 | 0.4660 | 0.5779 | 0.4614 | 0.5949 |
| Gather two more oak (ms) | 128 | 3.3967 | 3.7069 | 3.3940 | 3.6878 |
| All gathering tiers (ms) | 128 | 0.3857 | 0.4984 | 0.3893 | 0.5409 |
| Ready (ms) | 8 | 0.5909 | 1.0213 | 0.6282 | 0.8632 |
| First achievements response (ms) | 8 | 1.2714 | 2.7961 | 1.3296 | 2.5518 |
| Process elapsed (ms) | 8 | 841.1532 | 868.8860 | 838.3436 | 858.4300 |
| Server peak (KiB) | 8 | 2808.0 | 2812 | 2808.0 | 2816 |

Each run used eight Linux processes on CPUs 14 and 15. Each process played twenty independently prepared characters through 240 gathering actions. Four warmup characters left sixteen timed cycles. All twenty characters unlocked Prospector. A restart and a stale submission checked the saved outcome. Process elapsed time includes checks between requests. Server memory uses the process high-water mark.

The median request that earned Prospector took 3.3712 and 3.3514 ms. That includes gathering, progress, rendering and a file replacement. It does not measure the isolated cost of an achievement or compare the local process with a production database.

## Checking the merged release

The measured game predates the Friends release and its corrected [Forge receipt](../../tokens/results/REPORT.md#checking-the-release-after-review). Merging that release changed one program input here, `realm/app/src/forge_page.rt`. We built the [merged game](https://github.com/Clar17y/PocketRealm-Rattle/tree/9e44caea46fd9ab5ffb1f6f87b8a800b277da991) in a separate directory and kept the measured program and its timings as they were.

The rebuild took 226.28 seconds and reached 6,558,348 KiB. It reused cached results for 26 of its 44 steps. Other steps were already up to date from the Friends release, so this is not the time of a clean build. All 211 application tests passed, and the program matched its verification output with no outstanding axiom file. The packaged game then repeated all 40 campaign comparisons, including the nine tracked campaigns. Each output matched its recorded file byte for byte. The [receipt cases](../../tokens/results/protected.py) opened the exact copy, and the [inventory check](../../forge/results/inventory.py) still showed 4, 3, 2 and 0 pairs.

Merging the Friends release also lets several people play in one [private group](../../friends/README.md). We ran the packaged game with [three members](group.py). One turned tracking on, gathered twelve times and unlocked Prospector at the tenth. Their file matched the solo plan byte for byte after each of the four changes, apart from the character's name and two revision numbers that are one higher. The other members' files did not change. The game refused the same forms from another member, at their own address and at the first member's. After a restart the page showed the same achievements. The [record](group.json) lists the digests of the four saves.

The [release record](release.json) lists the changed file, the rebuilt program and every digest. The [checker](check.py) compares it with this report and the recorded campaigns. It does not check the digests of the rebuilt program and the changed file. We recorded those from the build. We did not repeat the full verification or the timings. Those sections describe the program at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/f3e3e08ef003a353bab8aaab985927ba88d412e8).
