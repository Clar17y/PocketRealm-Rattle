# Why 39 HP became 41 without a healing action

**Allocating Vitality changes the rate used to read elapsed regeneration.** The original allocation service leaves the stored health and timestamp alone. The next read applies the new rate to all the time since the last health update. A player can therefore see an immediate increase.

[Player guide](../README.md) · [Behavioral contract](../CONTRACT.md) · [Original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/attributesService.ts) · [Recorded build](build.json)

## A seven-second example

Our level 30 test adventurer had 35 stored HP, a seven-second-old clock, 5 Vitality and 29 unspent points. No time passed during the following actions.

| Reading | Before | After spending nine points |
|---|---:|---:|
| Vitality | 5 | 14 |
| Maximum HP | 125 | 170 |
| HP per second | 0.60 | 0.96 |
| Passive HP credited at read | 4 | 6 |
| HP shown | 39 | 41 |
| HP per rest turn | 3.0 | 4.8 |
| Unspent points | 29 | 20 |

We made this allocation through the browser on a disposable campaign. Spending the next ten points on Evasion raised speed from zero to one. The final ten went to Strength, bringing attack to 11, accuracy to 10 and base damage to 3–10. The save revision advanced from 37 to 40. No turns were spent and all six spending controls disappeared at zero balance. We checked desktop and 360-pixel layouts. An earlier explanation implied that the visible HP could never rise immediately. We corrected that text after this test.

At the other extreme, the five starting points plus all 99 earned points can reach 104 Vitality, 620 maximum HP without gear or 625 with a working starter belt and boots. A knockout still costs the amount stored at defeat. Changing gear or allocating points during recovery affects the health on return.

## Same field mouse, different fight

We repeated a Forest Edge encounter with the same seed, starting HP, stamina and level, varying only the attributes. These are [observed results](build_restart.json) from a deliberately high character level with Melee still at one.

| Strength | Evasion | First actor | Rounds | HP left |
|---:|---:|---|---:|---:|
| 0 | 0 | Field Mouse | 13 | 112 |
| 60 | 0 | Field Mouse | 1 | 123 |
| 60 | 9 | Field Mouse | 1 | 125 |
| 60 | 10 | Adventurer | 1 | 125 |

Nine Evasion made the mouse miss. Ten let the adventurer act first. At the same ending HP, the actions and random draws were different. The [restart checks](../../checks/build_restart.py) also changed Luck from zero to 99 on paired exploration runs. With the same final random word, one Spider Silk Belt went from Rare to Epic and one pair of Rat Hide Gloves went from Common to Uncommon. Changing Luck later left the original discovery unchanged.

## What was checked

All comparisons use the [pinned game](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31). The test harness substitutes isolated database records, gear, clocks and random words. It builds reference results before using the native executables. Inputs are selected for coverage. These are separate grids, and their sizes say nothing about the frequency of these outcomes in play.

| Evidence | Result |
|---|---|
| [Allocation and combat preparation](attributes_replay.json) | 116,101 inputs matched. Of these, 116,074 used original code and 27 tested local validation. The grid includes 100 levels, 16 gear masks and 400 maximum-HP cases. |
| [Hunts and ambushes](duels_replay.json) | 3,613 requests, including 26 invalid cases, across all 107 mobs. The comparison checked 59,889 rounds and 349,628 random draws. |
| [Rooms](formation_replay.json) | 3,621 fights and 21 refusals. Across 34,469 rounds there were 1,326 partial losses and two clears at zero HP. |
| [Cache rarity](fortune_replay.json) | 1,474 input rows, 420 pairs straddling cutoffs and 525 calls through the original cache service. Luck values through 104 cover a wider domain than the five-Vitality character can allocate. |
| [Service and campaign comparison](build_compare.json) | 132 submissions, 23 games and 23 restarts. The 73 accepted actions included 43 allocations. There were 59 refusals, including 14 stale forms. The fixture earned four new points and also used previously saved balances. |
| [Saved history](build_restart.json) | All seven retained report positions, two simultaneous requests for one point, an abandoned response, a restart after allocation, cache outcomes and 32 intentionally damaged saves. |

The [save extension](../../app/src/profile.rt) stores current attributes once and records only nonstarter historical profiles. It keeps hunt, trip and room inputs independent of later spending. At equal timestamps the game can check that the two profiles are comparable without assuming which action came first. The [campaign driver](../../checks/build_compare.py) compares complete saves through upgrades from the ten earlier formats. Its revision, local file representation and transport checks are local rules.

## Verification, repairs and cost

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/9cf33b2741392b6839ab1ceafe6fabb8eacd654c) preceded [allocation and healing](https://github.com/Clar17y/PocketRealm-Rattle/commit/189853625843d7b34d07ad9125c14f4b3cea510b), [combat and Luck](https://github.com/Clar17y/PocketRealm-Rattle/commit/741b53f1d01047fd4e7211f5c07ab584a40757ac) and the [first integrated character screen](https://github.com/Clar17y/PocketRealm-Rattle/commit/edddaaf9d692eda4357fb716c30a714704294e39). Rattle checks explicit properties of the [point debit and individual attributes](../src/lib.rt), [resource calculations](../../../resources/src/lib.rt), [combat bonuses](../../frontier/src/lib.rt), [room avoidance](../../arena/src/lib.rt) and [rarity calculation](../../fortune/src/lib.rt). The [negative controls](../../checks/controls.py) rejected all nine new faults. Five produced concrete solver examples. Equivalent edits passed. Whole campaigns and compatibility with the original service are tested empirically.

The first combat builds needed explicit level, promotion and avoidance bounds. A cache test needed an explicit loop bound. The first campaign test expected different receipt wording from the character screen. We kept the checks on amounts and totals and aligned the receipt text. A rendering test expected 128 HP after the belt broke. Only the boots' two-point bonus remained, so the correct maximum was 127. The missing-Evasion mutation produced both expected failed obligations without a solver example. The diagnostic test now requires those exact failures.

A more serious regression appeared in the earlier Forest Edge restart suite. After sharing the wider battle engine, the saved party reader accepted the mini-boss role in a zone that has no mini-bosses. Changing just the role field from 0 to 2 reproduced it. The [Forest Edge reader](../../app/src/site.rt) now checks its own mob and role limits. The shared engine still accepts mini-bosses in the wider world. Old suites passed without changing their expected results.

All 268 native tests in 29 targets passed, including 40 application tests. The full verification script took 1,329.65 seconds and rejected all 114 deliberate faults. That run used the build before the Vitality explanation changed. After changing the text we rebuilt, ran the native tests, repeated all six comparisons and all 20 earlier campaign suites, and timed the resulting executable. The final build and test command took 85.72 seconds with a peak of 3,382,108 KiB. The executable was 1,289,736 bytes. The build used cached actions. The [build record](build.json) identifies both binaries.

Separate workers prepared the screen, service projection, historical cases, timing workload and reader. The three combat modules now share the rounding step for promoted enemy stats. Room fights and wider-zone battles also share the function that writes HP, stamina, mana and their timestamps. Forest Edge hunts and journeys still update those fields directly. Integrating those changes required no human correction. Command wall time is different from total authoring effort or the cost of verification alone.

## Local HTTP timing

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/attribute_bench.py) · [Offline reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Allocate (ms) | 128 | 3.2309 | 3.5892 | 3.2272 | 3.4753 |
| Character (ms) | 128 | 0.3007 | 0.3733 | 0.2966 | 0.3683 |
| Ready (ms) | 8 | 0.6459 | 0.7475 | 0.6448 | 0.7429 |
| First character response (ms) | 8 | 1.0646 | 1.9862 | 1.0260 | 2.0729 |
| Process elapsed (ms) | 8 | 78.9304 | 89.5151 | 78.2761 | 82.6347 |
| Server peak (KiB) | 8 | 1190.0 | 1196 | 1192.0 | 1196 |

Each run launched eight local processes on CPUs 14 and 15. Each process spent 29 points across 20 allocations, reading the character page after each submission. Four warmup pairs left 128 timed samples per operation in each run. All processes finished at revision 57 with no unspent points and the original 1,000 turns. The driver checked the complete file after each write, unchanged reads, receipts and stale submissions.

Times include the local connection through receipt of the full response. Process elapsed includes checks. Server peak is Linux VmHWM. The nearest-rank p95 with eight samples is the maximum. The workload excludes browser rendering, a real network and production storage. No equivalent TypeScript deployment was measured.

## Remaining differences

The local adventurer keeps the original five points assigned to Vitality. The online game allows a choice during character creation. The local build still has one player, four wearable gear templates and automatic melee. Dexterity and Intelligence are recorded but cannot improve this melee rotation. New equipment, other styles, talents, manual actions, accounts and multiplayer remain open. The save limit is still 64 KiB.
