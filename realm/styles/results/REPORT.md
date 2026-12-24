# The same unarmed adventurer can earn two different kinds of XP

After a bow broke during an ambush, our test adventurer reached Ranged level eight. We removed the bow before the next two fights. An automatic site room credited Melee. A direct hunt credited Ranged. The [saved campaign](../../checks/styles_restart.py) checks the outcomes at the same clock setting and reopens the logs after a later switch to a staff.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Combat preparation](../src/lib.rt) · [Build and evidence](build.json)

## Why the paths differ

A direct hunt or ambush passes the [per-action scaling inputs](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L175-L222) to the engine. A weapon-scaled Light Attack uses the equipped weapon's skill. Empty hands select the highest attack skill. Ties favor Melee, then Ranged, then Magic.

An [automatic room](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.ts#L646-L710) uses combat stats prepared in advance. With no weapon and no requested style, that preparation defaults to Melee. The room never receives the independent per-action choice. Both outcomes above follow the source.

A broken weapon is another distinct case. It still determines the combat skill but contributes zero equipment bonuses. A working staff can attack magic defense instead of physical armor. Light Attack always costs ten stamina, even for a staff. The earlier melee-only resource assumptions would have capped mana at 53. A character with Magic 100 has a maximum of 350. Stamina depends on the Melee and Ranged levels and the Evasion skill, which remains at one here. Its maximum can now reach 301.

## A playable check

We opened a separate wounded character in Millbrook in a desktop browser. Choosing Kessa's Training Staff put a common 70-durability weapon in the backpack at no cost. Equipping it raised attack to six. The character rested all three pools for 30 turns and paid 50 to travel to Forest Edge. We checked the hunt on a 360-pixel screen.

The Field Mouse acted first. The fight took 27 rounds and cost 50 turns. HP fell from 125 to 84. The skill page showed four Magic XP and zero Melee and Ranged XP. The character gained one XP and the staff had 69.88 durability left. Removing it returned the next hunt to Melee. The previous receipt still named the staff and showed the original damage, XP and HP.

## Comparison with the pinned game

Each fixture uses the [original source](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) with deterministic inputs. The harness substitutes local data for database reads and services outside the action being tested. Two independent probe executables cover battle calculations. Separate HTTP checks use the native game and check persisted bytes.

| Recorded check | Coverage |
|---|---|
| [Duels](styles_replay.json) | 1,093 battles, 10,067 rounds, 57,442 random draws, 45 with broken weapons, 28 unarmed |
| [Squads](squad_replay.json) | 406 battles, 4,680 rounds, 23,941 random draws, 30 with broken weapons, 16 unarmed |
| [Kessa](kessa_compare.json) | 11 games, 33 restarts, 99 submissions (54 accepted, 45 refused) |
| [Restart checks](styles_restart.json) | 6 scenarios passed, 8 skill-gated weapons, 34 invalid saves rejected |

The [direct](../../checks/styles_replay.mjs) and [room](../../checks/squad_replay.mjs) grids each cover 107 foes and 15 weapon templates, including all three gifts and every weapon in the 36-template loot pool. We matched complete round histories, resource balances, hit counts and random cursors. The direct grid includes 370 hunts, 330 ordinary ambushes and 393 elite ambushes. The room grid includes 188 partial losses, 128 Wither observations and one win at zero HP. These are selected cases, not player win rates.

The [claim reference](../../checks/kessa-reference.mjs) and [campaign comparison](../../checks/kessa_compare.py) cover four kills and a skill level increase in each style. The near-level cases begin one XP short of the threshold. The [separate restart fixture](../../checks/styles_restart.py) starts four XP short when checking the eight higher-level drops. The weapon is refused before the last fight and available at the required level. These tests check the actual transition, not the time needed to play every level. Concurrent choices, a lost reply, withdrawal, broken ownership, discarding, knockout, recovery and old logs were also checked.

The claim route's description calls it a one-time gift. The [code](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L284-L331) tests whether the player currently owns any of the three starter templates. It has no separate lifetime flag. Removing a weapon from your hand or putting it in the stash retains ownership. Discarding it or destroying it during repair can reopen the choice. The native game preserves that distinction. The original route does not check the tutorial step or backpack limit. A full backpack can therefore become over capacity.

## What the verifier established

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/3feefe4d46a75abcc8a49627e222e2e050bce9ce) preceded the [style rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/06785891f681c84732269e61817c06f6dbee2701) and [application changes](https://github.com/Clar17y/PocketRealm-Rattle/commit/d7c9a50b6d676638ed49513ae263386a93bff399). Rattle checks explicit obligations on [claim choice and skill selection](../src/lib.rt), [attack preparation and pool replay](../../frontier/src/lib.rt), [room resource changes](../../arena/src/lib.rt) and [dynamic caps](../../rest/src/lib.rt). Nine new faults were refused, seven with solver examples. Equivalent edits passed. Whole service outcomes, persistence and the shared user interface were tested empirically.

The original proof replayed mana with a fixed cap of 53. We added a cap parameter to the new recurrence and kept the previous obligation for that case. The initial solver could not establish the specialization, even after we isolated the per-round operation. A [short equality proof](../../frontier/proofs/Lib.antt) substitutes 53 into the same function. It makes no assumption about floating-point equality. Several tests also needed explicit index and weapon bounds.

The first screen test intended to remove a bow after a fight but the character was knocked out. The revised fixture has enough health for that room. A separate knockout case retains the actual restriction. One campaign used a small stored XP balance and a high counter from an expired window. The initial reader rejected it before the original service could reset that window. The current code validates the counter and its clock independently, as for the other skills. We also preserved the earlier equipment transcript while checking the new training guidance instead of an obsolete permanent lock at level one.

The [application](../../app/src/discipline.rt) uses the original award logic for the one contributing combat skill. With this fixed rotation, successful damage and offensive resource spending point to the same skill. A future mixed-action template must split XP between contributors. We have not implemented that general case in the local game.

The final native build passed 326 tests across 33 targets, including 59 application tests. Before the last application changes the full [verification script](../../../scripts/verify-realm.sh) passed and rejected all 137 deliberate faults across the playable game. It took 1,671.02 seconds and reported 1,599,564 KiB peak resident memory. We then consolidated the older battle path, reused the skill lookup and removed a second equipment scan when rendering combat stats. That incremental build took 98.01 seconds with a peak of 3,836,512 KiB.

Review identified two ways that a damaged file could change a historical log. The reader now checks the lifetime mace grant for a broken main hand. It also adds the XP from all seven retained reports, using the original skill selection for each event. The combined awards cannot exceed the current balance for any skill or the character. These checks apply even when two submissions share a clock tick. The previous executable accepted all six altered files in the [paired tests](../../checks/styles_restart.py). The corrected build rejected all six and still opened their counterparts. This is a consistency check on local saves. It cannot establish their provenance.

The corrected build took 102.42 seconds with a peak of 3,846,800 KiB. We repeated all 24 earlier campaign comparisons, both new campaign checks, both battle grids and the timing script on this build. The fault controls target unchanged libraries. The measured executable was 1,460,224 bytes. Its bytes matched the compiler's verdict output, with no outstanding axiom file. This check does not prove the compiler correct.

The successful incremental style and combat checks took 61.03 and 30.33 seconds. Two integrated builds took 110.18 and 101.39 seconds, the latter with a peak of 3,868,172 KiB. These are selected runs with an existing toolchain and cache. Their wall times include native tests. They exclude earlier failed attempts, research and writing time. Automated workers built independent reference fixtures and application code. The solver and the comparisons caught different errors during integration. We have no controlled human-effort comparison.

## Local weapon selection and equipment

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/styles_bench.py) · [Offline reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Claim (ms) | 128 | 3.0281 | 3.3352 | 3.0457 | 3.5455 |
| Equip (ms) | 128 | 3.0444 | 3.2485 | 3.0440 | 3.4957 |
| Equipment (ms) | 128 | 0.3002 | 0.3708 | 0.2977 | 0.3670 |
| Remove (ms) | 128 | 3.0536 | 3.4516 | 3.0378 | 3.9103 |
| Discard (ms) | 128 | 3.0349 | 3.3611 | 3.0557 | 3.5897 |
| Ready (ms) | 8 | 0.6956 | 0.8029 | 0.6764 | 1.0939 |
| First weapons response (ms) | 8 | 1.0535 | 2.2113 | 1.0135 | 2.5562 |
| Process elapsed (ms) | 8 | 270.3873 | 276.8472 | 273.1382 | 333.4669 |
| Server peak (KiB) | 8 | 1638.0 | 1648 | 1642.0 | 1648 |

Each run used eight fresh Linux server processes on CPUs 14 and 15. Each process started with an older Forest Edge journey, a fixed clock and no weapon. We cycled through sword, bow and staff, claiming one, equipping it, reading the equipment screen, removing the weapon and discarding it. Four warmup cycles and sixteen recorded cycles per process give 128 samples per operation per run. The driver checked every written save and compared the equipment response with the previous equip receipt removed. It also tried stale and invalid requests outside the timing samples.

Request times include a local connection and the complete response. Startup and first response are measured from before launch. Process elapsed includes verification work. Peak memory comes from the server's Linux VmHWM. With eight processes, the nearest-rank p95 is the largest observation. These figures exclude browser rendering, wide-area network delays and a production database. They do not establish a speedup over a TypeScript server.

Our first timing run stopped at the earlier equipment workload. That check still expected a line without the new mana readout. We kept its previous checks, added the expected 53 / 53 mana to the workload and its offline fixture, and repeated the entire timing script. Only the final completed pair appears here.

## What remains

This release still uses one local campaign, the automatic Light Attack rotation and a 64 KiB save. Choosing a starter weapon does not create a new character or implement the tutorial. Mixed-action templates, talents, full crafting, accounts and multiplayer remain open. The Rattle executable serves the screens and processes actions directly. Node and Python are used to reproduce the comparisons and inspect the measurements.
