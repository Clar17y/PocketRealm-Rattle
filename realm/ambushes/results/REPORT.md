# Two ambushes and one health potion

Our prepared archer left Forest Edge with 60 HP, a nearly broken Training Bow and one Minor Health Potion. The trip used a four-step combat template. On turn 30 a Field Mouse appeared. The archer drank the potion and won in seven rounds. When a Forest Rat appeared on turn 64 the template started again at step one. This time the potion was gone. The archer defended.

The second fight lasted three rounds. The player returned with **90 HP**, 114 stamina, 38 mana and a broken bow. The browser at 360 pixels and the wider view showed the same outcome. The saved character matched the [expected bytes](../../checks/ambushes_bench.py). The starting levels, inventory, damage to the bow and random seed were supplied for this test.

[Play a journey](../README.md) · [Rules](../CONTRACT.md) · [Journey state](../../app/src/patrol.rt) · [Replay code](../../app/src/patrol_log.rt) · [Build record](build.json)

The Friends release retains the [original routes](../../friends/results/patrol_restart.json) and [original variations](../../friends/results/patrol_varied.json) from that build. The current checks select no focus explicitly and include the saved fight summaries in the variation file sizes and hashes.

## Why the second decision can change

The [original ambush resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts) runs separate fights in one journey. Health, stamina, mana and the remaining stock of carried potions cross that boundary. The new enemy, turn counter, effects, sickness and contribution totals start afresh. A skill gain during the trip does not replace the profile prepared at departure.

In a [controlled pair of fights](../../checks/patrol_replay.mjs), a win left about 16.8 stamina out of 277. A rule that requires more than 6% stamina selects Light Attack. Dropping the fraction gives 16, below the 16.62 threshold. The same fight then opens with Defend. The mana example left about 34.55 out of 341. A threshold of 10% lies at 34.1. Rounding down to 34 also flips the action. We preserve the binary64 pools through the trip and write integer values when it ends.

A potion that arrives as loot cannot be used in another ambush on the same trip. The game takes a snapshot of fourteen carried quantities and deducts from the remaining supply as each fight resolves. It applies those costs to the inventory once, including on an interrupted trip. Overflow, refunds and previous victories remain part of the same local change.

### Seven Ranged XP plus one Magic XP gave one character XP

The first encounter in the browser example granted three Ranged XP. The next granted four Ranged and one Magic. Each grant contributes 30% rounded down to character XP, so the player earned zero, one and zero. Applying the calculation to eight XP at once would give two. The last point of Magic advanced that skill from level one to two. Reopening the journey still used the earlier level and bow.

## What matched

| Recorded check | Coverage |
|---|---|
| [Original combat](patrol_replay.json) | 2,520 fights, 107 opponents, 50 actions, 43,778 rounds, 152,490 draws |
| [Encounter chains](patrol_replay.json) | 7 chains, 16 continuations, 2 cases where rounding down changed the decision |
| [Projected routes](patrol_restart.json) | 9 campaigns, 56 accepted actions, 221 rounds and 259 refunded turns |
| [Game-only variation](patrol_varied.json) | 400 journeys, 909 battles, 400 restarts and 400 stale requests refused |
| [Character creation](arrival_compare.json) | 16 saved snapshots |

The [original comparison](../../checks/tactics-reference.mjs) uses the pinned combat engine, preparation rules and skill shares with supplied profiles, enemies and draws. The [native probe](../../tactics/probe/src/main.rt) returns the exact resource bits, decisions, outcome, costs and random cursor. Of the 2,520 fights, 2,166 ended in victory, 98 in defeat and 256 in a draw. The corpus includes ten prefixes and the unprefixed case, 1,180 elites, 358 three-skill results and every carried potion type. These are selected cases. Their distribution does not estimate how frequently a player will win or find an elite.

The [campaign projections](../../checks/patrol-plans.mjs) and [HTTP checks](../../checks/patrol_restart.py) cover Forest Edge, the wider world and travel. They include 20 encounters, 16 victories, three defeats and one draw. Players spent 1,041 turns and got 259 back. The test checks the saved action and response, restart, stale forms, a lost reply, a wrong character, stock limits, insufficient turns and seventeen damaged saves. It also retains the automatic case for a player with no saved template.

That comparison deliberately selected routes with empty turns and combat. To exercise other event orders we [varied the game inputs](../../checks/patrol_varied.py) over five starting profiles with eighty seeds each. Of those 400 journeys, 156 had several fights and 84 had events between fights. This added 6,196 rounds. Every journey reopened with the expected saved results and refused its old form. This second check measures consistency of the Rattle game with its own archive. It supplies no independent TypeScript result for those 909 battles.

## What is proved, and what failed first

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/9310f727aa04176303613dbf497960a0c5ea32cd) preceded the [combat changes](https://github.com/Clar17y/PocketRealm-Rattle/commit/99b977a489fcc50a0e6756e6b0a862c9552e35cb) and [application changes](https://github.com/Clar17y/PocketRealm-Rattle/commit/a0860b1b71d3459ed430ca4f9b71b6c5c12b3463). New native obligations check pool boundaries, fresh and previously injured enemy health, and the order of prefix adjustment and elite promotion for HP and XP. The [combat code](../../tactics/src/lib.rt) reuses existing checks for thresholds, availability, effects and outcomes. All six new [deliberate faults](../../checks/controls.py) failed verification, two with a concrete counterexample. Equivalent expressions passed.

The first integrated build needed an explicit level bound for the saved XP window. An earlier test expected a free return with an active template to have no record. The new record distinguishes an uneventful return from an earlier paid route. The more consequential fault involved a character who levelled Magic through an ambush before ever choosing a weapon or taking a direct hunt. The old equipment validator could reject that history. A two-trip restart test now covers it.

The archive stores the departure inputs and per-fight random cursor and payments alongside the earlier events. Replay checks each fight against its stored outcome. Validation releases each reconstructed battle as soon as it has checked it. Rendering a requested journal still keeps the details needed for the page. Neither the HTTP transaction, event scheduler, floating-point equivalence to every possible original fight nor whole-save correctness follows from these proofs. A compact history has no independent record of every earlier action.

## Can an empty stamina potion stop the next ambush?

A review raised a specific case. Both branches choose Use Stamina Potion, no potion is available, and a Bleed tick wins the fight. The engine can select the same action a second time without another fallback. It charges five stamina even when the action cannot produce a drink.

A negative pool is possible in the opening round. That round begins with no active effects. Choosing the potion cannot damage the enemy or start a damage effect, so it cannot win that round. Later rounds first add at least 10.2 stamina under the [original rule](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/resources/staminaCalculator.ts) and [native calculation](../../../resources/src/lib.rt). Even a balance of −5 recovers to about 5.2 before the next five-point debit. Other actions clamp at zero.

In a [separate check](continuation.mjs) all 107 opponents reached the second round from zero stamina with that empty-potion choice. A second example spent all 25 stamina on Rending Slash. Round two started at 10.4. The empty potion cost five and Bleed dealt the last three damage. The next ambush began with **5.4 stamina** and also ended in victory. All [109 additional comparisons](continuation.json) matched the same verified probe byte for byte. They are separate from the original 2,520 cases. No combat change was needed.

This check was added after the timing capture. At this release, after building the probe, run `node realm/ambushes/results/continuation.mjs` at the repository root and compare its output to the linked JSON.

## Build cost

The first rules and probe run took 157.80 seconds. The final integrated build took 282.31 seconds and reached 5,477,396 KiB. The 1,949,816-byte executable matched its verification output without an outstanding axiom file. All 492 native tests across 40 targets passed, including 147 application tests. The updated character replay and 32 other previous checks passed. The [build manifest](build.json) binds 665 files to the recordings.

The [full verification script](../../../scripts/verify-realm.sh) took 4,136.28 seconds and reached 1,587,688 KiB. It rejected all 227 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used the existing cache. Other compilation could run at the same time. Separate workers handled battle logic, original projections, journey integration, replay, UI and measurements. These elapsed times cannot measure a human productivity gain or isolate the cost of proof search.

## Local exploration requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/ambushes_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Explore preview (ms) | 128 | 0.3683 | 0.4469 | 0.3755 | 0.4725 |
| Two ambushes (ms) | 128 | 3.1806 | 3.3950 | 3.2998 | 3.6401 |
| Journey replay (ms) | 128 | 0.3850 | 0.4770 | 0.3895 | 0.4787 |
| Ready (ms) | 8 | 0.5673 | 0.8758 | 0.6184 | 1.0118 |
| First characters response (ms) | 8 | 0.9554 | 2.1724 | 0.9966 | 2.3735 |
| Process elapsed (ms) | 8 | 301.7114 | 303.7029 | 313.1391 | 322.1211 |
| Server peak (KiB) | 8 | 2180.0 | 2184 | 2182.0 | 2188 |

Each run used eight measured processes with Linux CPU affinity 14 and 15. Each opened twenty prepared characters, omitting the first four from the request samples. The driver checks the preview, the paid journey and an immediate reload. It also starts a fresh process to read all twenty journals and reject a stale request outside the timed interval. The process elapsed time includes response and save checks between requests. Peak memory comes from the server's own high-water mark.

A trip with two ambushes took a median of 3.1806 and 3.2998 ms, including the local save and rendered journal. The figure covers one ten-round example on loopback. The online application has authentication, shared storage and services outside this experiment. There is no like-for-like online timing here.
