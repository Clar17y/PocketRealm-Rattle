# Equipping an adventurer in PocketRealm

**The Rattle game kept the same equipment, money, turn balance and health as the original service fixture over 207 submissions.** Two additional comparisons covered 32,054 equipment cases and 9,812 battles. The comparisons used the [pinned PocketRealm revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) with synthetic players and inventory rows.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Build and input hashes](build.json) · [Offline checker](check.py)

## Taking a new set into battle

We opened an older PR5 campaign at Forest Edge in a desktop browser. The synthetic Melee 100 adventurer had 125 HP, five occupied slots, 64,000 turns and 119 gold. The Spider Silk Belt raised maximum HP to 128. The gloves, boots and mace brought the totals to 112 attack, three armor, three dodge and 130 maximum HP. Actual HP remained 125. Only one backpack slot was still in use.

At a 360-pixel viewport we took the belt off and put it back on. Maximum HP went to 127 and back to 130. A Forest Rat acted first, took one HP and died in one round. The character gained six Melee XP, one character XP, two Rat Tails and one Copper Ore. Each armor piece had 59.97 durability left and the mace had 89.97. We confirmed a 75-turn repair. The mace refilled to a new maximum of 85. The campaign ended at revision 45 with 63,875 turns, 124 HP and 119 gold. The equipment page fit both viewports and the images loaded.

## Comparisons

| Evidence | What ran |
|---|---|
| [Equipment grid](kit_replay.json) · [reference](../../checks/kit-reference.mjs) | All 16 combinations of working slots, 64 eligibility decisions, 4,095 repair cases, 14,414 wear cases and 13,465 prices. The grid includes five rarities, all four templates, broken items, decay boundaries, all hit counts from zero through 500 and both wear multipliers. |
| [Equipped combat](armed_replay.json) · [driver](../../checks/armed_replay.mjs) | 1,978 direct fights, 3,925 ambushes and 3,909 room battles. The original and native resolvers agreed over 107,248 rounds and 615,640 random draws, including five draws in battle and 616 partial room defeats. |
| [Campaigns](gear_compare.json) · [service fixture](../../checks/gear-reference.mjs) | 23 games starting from two PR5, one PR6 and twenty PR7 saves. 132 accepted requests included 27 equips, 25 removals, 26 sales, five hunts, one recovery and 48 repairs. Of 75 refusals, 21 were stale submissions and 13 lacked turns. |
| [Persistence checks](gear_restart.json) · [driver](../../checks/gear_restart.py) | Fourteen groups covered precise room and ambush wear, migration, duplicates, clipped HP, potions, equipment breakage during all three battle modes, retained replays, repair while recovering, concurrent submissions, a lost reply and destruction. The game rejected 24 malformed states. |

The [application driver](../../checks/gear_compare.py) checks the response, displayed revision, health and saved state against a projection of the original service effects. It uses a fixed clock, in-memory data and controlled draws. Local form revisions, file limits and numeric identities are specific to this game. The server and [probe](../probe/src/main.rt) each matched their own verifier output byte for byte. The [build record](build.json) binds each comparison to its executable and raw result.

### What surprised us

* **Repair at full strength is a read in practice.** Of the 48 repairs, 19 kept the save, revision, balance and random stream unchanged. Twenty-two refilled an item and seven destroyed it. Damaged armor cost 50 turns. Broken armor and damaged maces cost 75. Broken maces cost 113.
* **Current health and stored health can differ.** Taking off a belt can make 130 stored HP display as 127. Putting it back on before a resource write restores the earlier reading. At knockout the amount due is fixed. A player can owe 130 turns after the pieces that granted the extra five HP break.
* **Combat history needs its own equipment inputs.** A long journey can break every item while later ambushes still use the original preparation. Replaying with the current clothing would change the fight. We persist the working slots for each latest hunt, trip and room. Our restart checks compare the log again after repair and removal.

## Proofs and corrections

The [human contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/6f027a2116ebde3ab60a04279d6a20f61dff55c2) preceded the [first implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/001c0d2a4e2dd74a914cb03d7a05e881b97973e1) and [application integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/175356c3190e72e9b695cad283ebc4f1c078cf6d). The [native equipment functions](../src/lib.rt) have explicit [specifications](../specs/Lib.antt) for bonuses, eligibility, prices, repair decay, wear and warnings. The formulas preserve the original floating-point steps. Integer arithmetic that rounds only the final result can change the outcome.

The [deliberate faults](../../checks/controls.py) cover two stat changes, early mace access, cheap repair, indestructibility, lighter wear, a missed warning, two price changes and armor incorrectly affecting magic. All ten failed verification. Five of these changes produced concrete examples. The equivalent level check passed. These checks constrain individual functions. They do not prove the application, randomness, UI, file protocol or fidelity of the original business rules.

The first combined-rest test omitted two updated pool timestamps. We fixed that expectation. The first combat build needed a direct standard-library dependency, and the next needed explicit bounds in tests. An initial PR6 fixture claimed a learned recipe without a qualifying room. We replaced it with a legitimate two-mouse history. The first mutation run expected examples on the wrong rejected goals. We corrected the diagnostic classifications while retaining the obligations. The first offline report check preceded the report file and correctly failed on the missing file.

The integrated build took 79.74 seconds. A later build with the simplified reader for saved campaigns and application tests took 45.99 seconds and peaked at 2,142,560 KiB for the timed command. Both reused earlier build work. After review we removed two unused masks from the application wear loop. The shipping build took 56.53 seconds, peaked at 2,160,316 KiB and produced a 789,816-byte executable. All 146 native tests across 17 targets passed, including seven equipment tests and six application tests. Agents worked on the kernels, application, comparisons and checks in parallel where ownership allowed. No human correction was needed for this increment. These timings do not estimate engineering labor or a cold compiler build.

### An extra check after review

The first breakage test started items at just 0.01 durability. Any positive wear would break them, so it could miss a wrong multiplier. The [site service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.ts) counts raid hits and uses the [default multiplier of one](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/durabilityService.ts). An elite ambush uses 1.5 even with no prefix.

We added two full-durability saves. An unprefixed elite on turn 87 hit once and took one hit. Armor finished at 59.95 and the mace at 89.95. In a two-mouse room the player hit twice and took one hit. Armor finished at 59.97 and the mace at 89.94. The [original log and wear checks](../../checks/armed_replay.mjs) and [native save checks](../../checks/gear_restart.py) assert the same hundredths. We reran the affected builds, both comparison grids, current and earlier campaigns and timings. The prior full run took 673.74 seconds and rejected 68 deliberate faults. The review changes left the proof controls and their targets intact.

## Local HTTP performance

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/gear_bench.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Swap belt (ms) | 128 | 3.0734 | 3.3087 | 3.3104 | 3.5649 |
| Repair mace (ms) | 128 | 3.0605 | 3.3103 | 3.3248 | 3.6399 |
| Sell mace (ms) | 128 | 3.0603 | 3.3686 | 3.3061 | 3.5178 |
| Equipment (ms) | 128 | 0.2959 | 0.3901 | 0.3125 | 0.3677 |
| Ready (ms) | 8 | 0.6615 | 0.8681 | 0.6417 | 0.7598 |
| First equipment response (ms) | 8 | 1.1111 | 2.4398 | 1.0480 | 2.0583 |
| Process elapsed (ms) | 8 | 216.0636 | 225.1610 | 231.8613 | 238.9435 |
| Server peak (KiB) | 8 | 1000.0 | 1008 | 1002.0 | 1004 |

Each run started eight new local processes on CPUs 14 and 15. Every process swapped between two belts, repaired and sold one mace, then read the equipment page. We repeated this sequence twenty times and excluded four warmup cycles from request statistics. All processes ended at revision 97 with 62,500 turns and 519 gold. The driver checked the intermediate saves, rendered receipts and unchanged reads.

Request times cover the client connection through the complete response. Process elapsed includes checks. Peak memory is the server's approximate Linux VmHWM. With eight starts the nearest-rank 95th percentile is the largest sample. These figures omit browser rendering, production database calls and multiplayer contention. We did not time an equivalent TypeScript HTTP application here.
