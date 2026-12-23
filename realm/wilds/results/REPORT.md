# Forest Edge fights on a saved character

**All 8,474 engine fights agreed round by round with the original game.** The separate [campaign comparison](hunt_compare.json) matched 325 submissions across 161 synthetic saves. The local server spent a median 3.20 ms and 3.00 ms in two runs completing a fight request with its saved outcome and rendered battle history.

[Try a hunt](../README.md) · [Behavioral contract](../CONTRACT.md) · [Engine replay](wild_fights.json) · [Restart cases](hunt_restart.json) · [Build record](build.json)

## What happened in the browser

A fixed-clock character with 35 HP rested for 30 turns and paid 50 to leave Millbrook. With 125 HP and 64,720 turns, the player chose a Field Mouse. After 42 rounds the player had 61 HP, 93 stamina and 53 mana. The mouse dropped nothing. The win added four Melee XP, one character XP and one bestiary kill. The fight left 64,670 turns.

The next opponent, a Swift Great Boar, took two damage and knocked the player out. It retained 38 of 40 HP. The player returned to Millbrook at zero HP. Recovery cost 125 turns and restored 31 HP, leaving 64,495 turns. The next outward trip cost 50 again. We inspected the desktop hunt page and the hunt and encounter screens at a 360-pixel viewport. No images were missing and the phone layout fit horizontally.

## How the comparison works

The [reference driver](../../checks/wild-reference.mjs) loads the seeded monsters, equipment-free player calculations, original template converter and combat engine at [the PocketRealm pin](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat). It supplies the same deterministic draws to both programs. The [probe comparison](../../checks/wild_fights.mjs) covers all eleven species with every prefix, including no prefix. It checks initiative, the final draw cursor and seed, round actions, damage, remaining HP, floored pools, maximum HP and XP. Some synthetic reencounters intentionally start with more HP than a new prefix permits.

| Engine outcome | Fights |
|---|---:|
| Victory | 3,719 |
| Defeat | 4,696 |
| Draw | 59 |

These fights covered 150,110 rounds and 911,926 draws. The comparison observes integer resources after each round. Fractional calculations are also exercised by dedicated native tests. The unarmed template has only Light Attack and the automatic Defend fallback. The sample does not establish equivalence for equipped or custom templates.

The [route fixture](../../checks/hunt-reference.mjs) calls the original zone combat service with synthetic storage and fixed time. It retains actual loot, reencounter, defeat, turn and XP logic. It replaces validation of synthetic identifiers and external side effects. Travel after a knockout is projected with the original turn bank. The [native driver](../../checks/hunt_compare.py) compares the saved bytes after every command, including refusals. Revisions, rollback across several writes, the local storage limits and the PR4 file representation belong to this port. The local store keeps one injury per species. The original [database schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma) indexes player and zone without a uniqueness constraint for player, zone and species. The fixture does not cover duplicate database rows.

Of 165 paid fights, 118 ended in victory, 24 in knockout, 14 in a wounded escape, eight in a clean escape and one in a draw. Another seven accepted requests covered recovery, travel and five sales. The 153 refusals included 128 stale retries and 16 local stock-limit cases. The [restart tests](../../checks/hunt_restart.py) exercise a lost receipt, two clients submitting the same form, retained training and hunt logs, workshop actions, an increased stamina cap, a five-year gap and invalid saves. The earlier 298 service actions, 91 field actions, 128 workshop submissions and 3,460 training fights still passed.

## What failed and why

The first service comparison disagreed on the next random word in 20 cases. One save was also missing Raw Amber. The first implementation processed only the 31 consecutive Forest Edge entries. Three [later gem rows](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/drops.ts) belong to the same creatures. Each requires a roll even on a miss. The [corrected table](../../spoils/src/lib.rt) includes all 34 entries. The tests force Rough Ruby, Raw Amber and Tree Resin drops, then repeat with the relevant stack full. Two artificial starters also combined a six-XP win with zero lifetime Melee XP. The revised fixtures preserve the earlier win.

The pre-implementation [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/dced502d953fb479a561354ca1598839cc0c2999) precedes the [first integrated port](https://github.com/Clar17y/PocketRealm-Rattle/commit/634e94b4b10add59c9f20dfc1abde33b7928f13a). Checking the new native package first required a proof tactic and a decreasing size for the round recursion. The next build rejected test indexing without sufficient length information. Explicit log-size assertions resolved it. The application also had to prove the price and XP preconditions at the service boundary.

[Combat obligations](../specs/Lib.antt) and [source postconditions](../src/lib.rt) cover the generator step, draw conversion, scaling, defence, action costs, resource regeneration, upper bounds on draws and suppression of a second hit after a kill. The [loot package](../../spoils/src/lib.rt) checks injury retention, chance and quantity calculations using earlier kernels. HTTP, full combat equivalence, save semantics and compensation across actions rely on testing.

Two equivalent edits passed. All ten new [deliberate faults](../../checks/controls.py) failed the required goals. Three had solver witnesses, covering the random stream and two injury faults. The posthumous-hit mutation failed both obligations without a displayed witness. Our initial expected-witness classification was wrong and refused the run. We kept the goal requirements and corrected the classification. All 40 damaged diagnostic variants were rejected. The application now has 30 negative controls and 72 native tests. Full verification took 296.40 seconds before simplifying field serialization and clock projection. Rebuilding the simplified game and rerunning the native test targets took 31.57 seconds with a warm cache and peak resident memory of 1,842,544 KiB. The O3 executable is 566,008 bytes. The build record covers 218 source files. After simplification we repeated all campaign and engine comparisons and restart checks. Their outputs remained byte-identical. The build record pairs the three new reports with the SHA-256 of the application or simulation probe that produced each result. The offline checker validates those recorded pairings and result bytes. It does not reconstruct the executables. The original simulation, reference, loot, service and UI worker assignments took about 490, 208, 300, 440 and 302 seconds respectively. Their work overlaps and excludes host integration and verification.

## Local request timings

[Measurement driver](../../checks/hunt_bench.py) · [First run](timing.json) · [Repeat](repeat.json) · [Offline checker](check.py) · [Earlier run before simplification](https://github.com/Clar17y/PocketRealm-Rattle/blob/d56d223280341d998da74fddfaae9ecf6186d2d6/realm/wilds/results/timing.json)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Fight (ms) | 128 | 3.2019 | 3.5569 | 2.9977 | 3.2535 |
| Replay (ms) | 128 | 0.3002 | 0.3756 | 0.2908 | 0.3600 |
| Ready (ms) | 8 | 0.5887 | 0.7642 | 0.6085 | 0.7198 |
| First hunt response (ms) | 8 | 0.9340 | 2.0967 | 0.9441 | 1.9414 |
| Server peak (KiB) | 8 | 726.0 | 728 | 724.0 | 732 |

Each run used eight new private servers on CPUs 14 and 15. A deterministic sequence of twenty ordinary Field Mice produced twenty victories and 516 rounds per process. The first four fights warmed each process. A paid fight returns a complete page and saves the character. Its separate replay reconstructs the battle without a write. Timings include connection and reading the complete response. Validation and nineteen rests occurred outside timed intervals. The last fight raised Melee to level two. Every final save had revision 40 and 62,745 turns.

Startup measures launch to the local listener and launch through receiving the first bestiary. Peak memory is approximate Linux VmHWM for the server only. The nearest-rank 95th percentile is the maximum of eight startup observations. The earlier build recorded 2.90 and 2.99 ms median per fight. These runs do not demonstrate a speedup from the cleanup. They measure one local character on Linux and exclude browser rendering, external services, a multiplayer database and a matched TypeScript deployment.
