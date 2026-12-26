# Four points of combat XP can give zero character XP

In a new Forest Edge game we learned Fire Bolt and saved a two-step template called **Ember & Steel**. A Field Mouse survived the spell. Heavy Attack ended the fight in round two. Health fell from 100 to 96, stamina from 100 to 68 and mana from 50 to 40. The fight cost 50 turns and paid three Melee XP and one Magic XP.

A single award of four combat XP would have given one character XP. The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatOrchestrationService.ts) awards skills separately. Thirty percent of three rounds down to zero. Thirty percent of one also rounds down to zero. The character received zero XP, exactly as the [native settlement](../../app/src/direct.rt) calculated.

We played this example through the browser at 360 pixels wide in a disposable campaign. After resetting talents, the saved encounter still showed the spell. The next preview showed Defend in its place. These are different questions for the player. What happened then depends on the character at departure. What will happen next depends on the choices still available.

[How to try it](../README.md) · [Contract](../CONTRACT.md) · [Combat engine](../src/lib.rt) · [Contribution rules](../../shares/src/lib.rt) · [Build record](build.json)

## What matched

| Recorded check | Coverage |
|---|---|
| [Hunts](tactics_replay.json) | 2,936 fights, 107 foes, 50 actions, 41,252 rounds and 175,366 random draws |
| [Outcomes](tactics_replay.json) | 2,367 victories, 420 defeats, 149 draws, 1,124 wins paying multiple skills |
| [Contribution split](shares_replay.json) | 30,018 original requests, 4 local input checks, 3,361 top ties |
| [Campaign reference](hunt-plans.json) | 8 cases and 131 rounds |
| [Restart checks](tactics_restart.json) | 6 scenarios passed, 35 malformed saves rejected |
| [First day](arrival_compare.json) | 2 characters, 4 restarts and 16 snapshots |

The [battle fixture](../../checks/tactics-reference.mjs) calls the pinned preparation and [template combat engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts) with a synthetic character, supplied items and a deterministic stream of draws. We check the [native response](../probe/src/main.rt) against each [original result](../../checks/tactics_replay.mjs). Both sides return round damage, pools, intended and actual choices, whether a move executed, heals, effect damage, potion use, hit counts, contributions and the next draw position. The player moved first in 1,739 fights. The enemy moved first in 1,197. Every defined player action executed at least once. All 107 enemies participated in the fixtures, including numerical templates outside the standard hunt menu.

In 141 fights the original last log entry and final resource balances differed. Acting first can kill the opponent before the opponent's move executes. That move can still cost resources. The fixture checks the interruption, keeps the final paid amounts and compares them to the native result. Two condition checks would have taken a different branch if the remaining resource had been rounded down before the comparison. We retain the fractional values during combat.

A missing potion can trigger an affordable second choice or Defend. The fixture records 494 alternative choices and 4,635 potion fallbacks to Defend. The nine carried item types in this build include three health potions, a stamina potion, two temporary buffs and three mana potions. No stash stock is taken. The [inventory checks](../../checks/tactics_restart.py) include a potion freeing a slot, pending loot, a draw and a defeat. Some consumables and advanced characters are supplied by tests. Being able to simulate an item does not establish a playable way of acquiring it.

## Why payment needs its own test

For a win, sum damage and half the resource cost for each skill. The native implementation doubles every weight to keep the half units exact. Divide the XP in proportion using the original floating-point order and floor each share. The strongest contributor receives the remainder. Ties prefer Melee, then Ranged, then Magic. The no-contribution fallback follows the weapon or defaults to Melee. Only a win pays. The [separate replay](../../checks/shares_replay.mjs) calls the original split function and records its grant calls, including zero amounts. The four locally invalid inputs are outside that comparison.

In the fight grid, 443 victories produced a positive share for all three skills. A controlled Deep Forest hunt took Ranged and Magic past level one at the same time. Both began at 79 XP. The Ranged window expired exactly at twelve hours and the new window contained 14 XP. Magic stayed in its old window with 83 XP. The next resource read gave a maximum of 56 mana. The archived fight used the earlier levels and the working bow after the player reset talents and put the weapon away.

## Saving an encounter

The [campaign reference](../../checks/hunt-plans.mjs) checks eight selected battles separately. The [HTTP suite](../../checks/tactics_restart.py) compares exact stored bytes. Two copies of one fight form raced. Only one paid for the hunt. Other cases include an unread reply on a named character, a returning injured enemy, a 100-round draw, a full bag and an oversized proposal. The [creation replay](arrival_compare.json) retains the earlier starting states, original comparison and projected writes. Its response hash changed as the game began showing the new hunt controls.

The local game keeps separate reports for Forest Edge and the wider world. The new `PR17` record retains the slots, earlier talent masks, starting stock and actual skill awards. The other records already contain departure stats, working equipment, weapon choice, enemy, prefix and seed. The server replays the combat with those earlier values. It checks that each saved grant fits within its raw share, that character rounding agrees and that retained awards fit the player's totals. A later efficiency window can replace an earlier one. The reader cannot reconstruct every historical efficiency decision from the current counters.

We tried 35 malformed saves, including records with no corresponding battle, impossible potion supplies, a nonexistent action, wrong skill payments and XP on a non-win. A locally writable file can still be replaced with another internally valid one. The checks provide consistency, with no account authentication or protection from a malicious owner.

## Proof boundaries and repairs

The [written rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/450a7840d7b1dd3a7c51bd81478f72e05376a580) preceded the [XP calculations](https://github.com/Clar17y/PocketRealm-Rattle/commit/6aca40fac47e623415e5e0fa18429a42340937ad), [combat implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/4e46dc45848a152e719f12306dcf703f1ed5d3ca) and [application change](https://github.com/Clar17y/PocketRealm-Rattle/commit/f62ee5152aada47a6bfb35e270305b6f22a19057). Formal obligations cover [selected combat decisions](../specs/Lib.antt), including strict resource thresholds, regeneration timing, fallback, effect age, damage scaling, armor penetration and win, loss or draw classification. The [XP code](../../shares/src/lib.rt) checks weight, priority, division and conservation given an affordable set of shares. A runtime check rejects over-allocation before settling the remainder. The proof does not establish every interaction in the full combat loop or equivalence to the deployed service. The comparison, save, browser and restart results are empirical.

An early combat build needed explicit bounds. One test assumed the Elixir would be used on the second pass. The original character was still sick and used it on round 14. A separate test for the two saved encounters expected the wrong outcome with a Greater Mana Potion. The identical original and native fight took 36 rounds, left 11 HP and ended at cursor 2,819,133,458. We corrected the assumptions and added the case to the replay. A merge of two sets of deliberate faults also left an unclosed entry in the proof driver. We repaired the syntax and ran all three affected groups. Seventeen new faults were refused. Nine produced concrete solver examples. Equivalent variants passed.

The cleanup shares action costs between previews and combat, validates the two kinds of historical victory through one function and computes the totals available for earlier awards once. The Skills display now distinguishes weapon scaling from the several possible recipients of XP on a custom hunt. We did not time those changes separately.

## Build and verification cost

The first checked XP build took 70.96 seconds. The successful combat library build took 33.52 seconds. The [verification script](../../../scripts/verify-realm.sh) then ran across the application in 2,723.26 seconds with peak resident memory of 1,523,996 KiB. All 189 deliberate faults were refused. This was after the hunt cleanup and before the editor's [two presentation edits](../../rotations/results/REPORT.md#final-page-changes).

After those edits the measured application build took 169.07 seconds with peak resident memory of 4,610,020 KiB. The 1,753,344-byte game matched its verdict file with no outstanding axiom file. The 38 native targets passed 405 tests, including 95 application tests. We reran both probes, the new hunt suite, 30 prior campaign checks and both timing runs. The 30 include the recorded character creation replay and 29 other checks. These incremental builds shared a cache. Other work could run during compilation. Automated workers separately prepared the combat logic, comparisons, game controls and test campaigns. These measurements do not isolate authoring costs or compare with a human development team.

## Local requests

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/tactics_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Hunt preview (ms) | 128 | 0.3724 | 0.4578 | 0.3875 | 0.4709 |
| Direct hunt (ms) | 128 | 3.4611 | 3.6745 | 3.4764 | 3.8814 |
| Magic talents (ms) | 128 | 0.3976 | 0.4523 | 0.4036 | 0.4959 |
| Talent reset (ms) | 128 | 3.1117 | 3.2912 | 3.1436 | 3.4990 |
| Archived encounter (ms) | 128 | 0.3837 | 0.4699 | 0.3915 | 0.5336 |
| Ready (ms) | 8 | 0.6100 | 0.8255 | 0.5902 | 0.8046 |
| First characters response (ms) | 8 | 1.0566 | 2.2021 | 1.0114 | 2.4038 |
| Process elapsed (ms) | 8 | 521.6777 | 534.5059 | 529.4487 | 567.3052 |
| Server peak (KiB) | 8 | 1878.0 | 1888 | 1880.0 | 1884 |

Each run started eight fresh Linux processes on CPUs 14 and 15. Each process opened a directory of twenty prepared characters at a fixed clock. The first four cycles warmed the server. Every cycle read a hunt preview, played a ten-round battle with one health potion, opened the Magic tree, reset the talent choices and read the earlier encounter. Each character began with 64,000 turns, paid 50 for the fight and 50,000 for the reset, and finished with 13,950. The saved victory still paid three Melee XP and one Magic XP. The driver checked the character's file and rejected a stale form after measurement.

Each request includes connecting over loopback and reading the complete response. Elapsed time includes validation work by the driver. Server memory is Linux VmHWM. With eight process observations the nearest-rank p95 is the largest value. The workload excludes browser painting, a production database and remote players. It cannot establish an improvement in online latency.

## Release check

An encounter made without a saved template uses the older hunt record. A `PR17` encounter always has at least one slot. We removed unreachable text that described an empty `PR17` record as the starter rotation. The [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/e0cf7b444765c3931f86a12e1e099b2643939693) retains the inputs used by the timing table. The release rebuild took 287.48 seconds, reached 4,687,788 KiB and passed all 38 targets. The two application captures matched again. Across another eight processes the complete sequence of server responses matched the measured workload. The release binary had SHA-256 `4bbdfd3b18feaf09a30ff01b6c16e30295131d6497aec61e35520b90ccd7c9c8`.

The battle probe compares decisions and their effects on combat. It does not export every displayed effect name or the opponent's action label. Selected page tests cover the text. A long template can also fit the library but leave too little room to save a copy with the next encounter. That proposal is refused before the charge is saved.

## Combat paths at the time of the timing run

Only a direct hunt uses the player's rotation here. The earlier no-template hunt remains available. The game still resolves exploration, travel and site battles automatically. Resolving the next ambush needs the remaining supplies and the exact fractional pools left by the preceding encounter. A single direct hunt does not test those transitions.

## Ordered combat journals

The [journal comparison](fightlog_replay.json) covers 13,333 direct hunts, 6,667 ambushes and 1,000 Arena spars. Across 214,078 rounds and 810,351 draws, all 561,362 entries matched the pinned engine. The [driver](../../checks/fightlog_replay.mjs) serializes both arrays independently with `JSON.stringify` and checks byte equality, including omitted fields, messages and key order. It also checks the outcome and random cursor. The two digests cover the first 20 fights and the entire run, each fight followed by LF. The [adapter](../../checks/fightlog.mjs) takes the native probe fields, native catalogues and the two input names. It never reads the reference log.

All 107 foes, 50 player actions, 23 actions applying effects, 14 bottles and 20 die faces occurred. The cases include 82,718 rolled misses, 3,234 avoidances without a roll, 7,941 critical hits, 28 successful cleanses and 2,342 drinks restoring zero. Bleed, Burn, Death Mark, Poison and Regeneration produced 5,717 damage ticks and 7,641 healing ticks. In 627 checks the original recorded a negative accuracy modifier alongside a hit score of one.

The original reports defence reduction before rounding the critical product and applying Defend. Subtracting the reported reduction from the raw strike can give the wrong result. The local pages show the original reduction and the final damage separately. The final debit on an interrupted move still comes after the last snapshot. An unrolled avoidance has no sample to display. The [formal rules](../specs/Lib.antt) cover the arithmetic of the reduction and the capped gain. Ordering, omissions and exact serialization are checked empirically.

The game replays the saved inputs to show these events and keeps the save format unchanged. Settlement and save validation can skip the event list. Summary-only records keep their earlier display. The timing measurements above predate this change.

Site rooms use a different resolver. The [room comparison](../../checks/siteplay_replay.mjs) checks each single-sample hit test, including splash attempts, the amount each bottle restored before regeneration, and the stat, modifier and ongoing damage of surviving effects. These checks ran alongside the existing round comparison for 43,201 rounds. The [stored record](../../siteplay/results/siteplay_replay.json) matched byte for byte. A blocked or guaranteed enemy move has no sample. World boss history can show a participant's retained choice, critical hit, targeting, damage, healing and balances. It cannot recover the original roll from that summary.

### Journal verification

The proof-enabled tests for tactics, Arena, rooms, world bosses and expeditions passed. All 16 deliberate tactics faults were refused, including truncating the restored amount and ignoring the critical multiplier in defence reduction. The earlier hunt, ambush, potion, guild, Arena, room, world boss and expedition comparison records stayed byte-identical.

The proved application matched the [direct hunt campaign](tactics_restart.json), including eight plans and 35 invalid saves. The patrol, Arena, boss and expedition campaigns matched their records. The [room campaign](../../siteplay/results/siteplay_restart.json) matched on a separate run covering 16 fights and 121 rounds. The first run observed completed writes only. The separate run also interrupted a write before replacement.

The whole proof-enabled application test suite passed in 119.8 seconds after two runs reached the 900-second limit. The executable hash and timeout stayed unchanged.

The combined campaign run matched 56 of 61 records. Besides the room interruption, the account and trophy exchange checks missed required interruption cases. A separate [trophy exchange run](../../vex/results/vex_restart.json) matched after observing six interruptions during writes. The [account check](../../accounts/results/account_restart.json) matched on a later run that observed both sides of the password file exchange. Across runs, 59 of 61 records matched. The wiki page sizes and the first-day HTTP replay digest differed from the stored wiki records. The page content hashes, first-day projections and saved bytes passed their checks. The earlier 360-pixel browser measurement does not cover the new journal.
