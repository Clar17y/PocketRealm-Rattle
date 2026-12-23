# Beyond the first two locations

**A player can now reach all eleven seeded locations from Millbrook in the native game.** The server handles both towns, nine separate exploration tracks, ambushes, hunts, drops and gathering. The [HTTP comparison](world_compare.json) matched the expected save after every accepted action and preserved the original bytes on refusal. It covered 264 submissions across 159 campaigns. The [restart tests](world_restart.json) also reopened 448 newly explored wilderness campaigns.

[Player guide](../README.md) · [Map contract](../CONTRACT.md) · [Wilderness contract](../../frontier/CONTRACT.md) · [Executable and source record](build.json) · [Offline checks](check.py)

## What happened on a trip

An equipped Melee 100 adventurer at Forest Edge had 64,000 turns and 130 HP. Four locations were known. In a desktop browser we selected Deep Forest. The route cost 50 turns. Two ambushes left the player with 90 HP, 66 additional Melee XP and 19 additional character XP.

At a 360-pixel viewport we offered another 2,500 turns to explore. All 2,500 counted toward Deep Forest's 45,000. The journey ended with 49 HP and awarded 219 Melee XP and 59 character XP. A cache yielded Cut Sap, Cut Pearl and Cut Sapphire. The journey also revealed two Maple Log deposits and a Tin Ore deposit.

We used 30 turns on the new tin deposit. It fell from 73 to 63 units and the character gained ten Tin Ore. A direct fight against a Young Wolf took 50 turns. The player acted first and won in one round. Returning to Forest Edge spent no turns or HP. All three starter gathering spots still had their original 80 units. The checked pages fit without horizontal scrolling. This was one synthetic playthrough, independent of the player's own campaign.

## Three rules that affect a journey

**Walking back changes the next fare.** The original [route service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts) tests the previous location first and swaps it on return. Both directions of a repeated shuttle stay free. A leaf with just one connection can only retrace its path. We tested all 20 directed connections for free returns and all 16 that permit a paid departure. Sunken Ruins has a seeded fare of 600, but its sole neighbor is Haunted Marsh. Ordinary play uses the marsh’s 400-turn fare on entry and a free return.

**Arriving in Thornwall bypasses two exploration thresholds.** The seed lists 40% and 60% for its forward connections. The [town discovery helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneDiscoveryService.ts) reveals both neighbors immediately. A later knockout in Haunted Marsh returned the character to Thornwall. The ambush occurred on turn 15 of a 400-turn departure. The other 385 turns came back, and the next departure was paid.

**An unsuccessful trip can still earn loot.** All paid wilderness ambush checks occur before combat. Each fight uses the departure level and equipment bonuses, even if a piece breaks en route. Health, exact stamina, mana and item condition evolve between fights. Five interrupted trips in the comparison had already earned both XP and drops. A defeat on the last turn earns no refund.

## What was compared

| Evidence | Scope |
|---|---|
| [Map and fares](atlas_replay.json) · [driver](../../checks/atlas_replay.mjs) | 3,300 cases. Names, rates, all zone pairs, discovery thresholds, town arrivals, refunds and 2,048 possible discovery masks plus an out-of-range mask. |
| [Travel and exploration](land_replay.json) · [driver](../../checks/land_replay.mjs) | 26,551 cases covering 1,728,600 exploration turns and 28,224 paid travel checks. Compared the position in the random sequence as well as the selected mobs, prefixes, roles and resources. |
| [Single-opponent combat](frontier_replay.json) · [driver](../../checks/frontier_replay.mjs) | 5,337 requests including 18 invalid inputs. The 5,319 resolved fights took 73,723 rounds and 464,608 draws. They included 16,674 spell actions, 350 heals, three draws at the round limit and all 16 combinations of working equipment. |
| [Gathering, drops and prices](harvest_replay.json) · [driver](../../checks/harvest_replay.mjs) | 78,174 requests across all 25 resource templates, 107 opponents, 318 loot rows and 88 stackable item templates. Includes 50 level transitions and 14,607 successful fixed-quantity rolls. |
| [Sites and events](places_replay.json) · [driver](../../checks/places_replay.mjs) | 33,646 requests. The 28,140 site discoveries contained 214,688 occupants across 19 families. Boss eligibility included a creature from a different zone sharing a family. |
| [Hidden caches](relics_replay.json) · [driver](../../checks/relics_replay.mjs) | 46,627 requests. Includes 46,440 cache cases, 19,247 fallback rolls, 3,713 gear overflows, 15 cut gems, 36 equipment templates and five rarities. |

The 193,635 requests above went to six different executables. Each probe had to match its own verdict. The [build record](build.json) binds each result to the relevant binary and to the raw JSON bytes. Catalog generators check [world rows](../../checks/roster.mjs) and [equipment](../../checks/relics.mjs) against pinned Git objects. Thirty-two expedition creatures are outside the 107 world rows. The two boss templates appear in numerical checks without creating a shared online boss.

### Campaigns and persistence

The [offline fixture](../../checks/world-reference.mjs) uses original TypeScript functions from [PocketRealm at 49b2bb4](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) with synthetic owners, zone relationships and fixed time. Its travel projection keeps the route checks, charges and both abort branches. It supplies an in-memory composition of combat, rewards and discovery in place of the live service dependencies. The [HTTP driver](../../checks/world_compare.py) builds expected files before launching the game.

Of the 213 accepted actions, 120 were trips, 60 were exploration runs, 17 were gathering submissions and 16 were direct fights. The other 51 requests were refused. The travel sample included 73 free and 47 paid journeys, with 26 travel refunds. Exploration added another twelve refunds. The fixture excludes equipment, overflows, premium, multiplayer effects, advancing clocks and returning-injury retries. Its local position fields, turn accounting, representation of items and atomic save protocol are projections.

The [separate restart suite](../../checks/world_restart.py) covers paid travel after a lost reply, a simultaneous choice of two destinations, old saves, equipment wear, damaged opponents, gains across zones, storage, sale and travel home after a knockout. It rejects 45 malformed files, distinguishes a future clock and compares 295 served images with staged bytes. The additional 448 runs combined all eight later wilderness zones with the four exploration tiers, equipped and unequipped players and varying inventory pressure. They included 222 saves with pending items and 237 knockouts. This is a restart and state-consistency test, separate from the original-service comparison.

## Verification and changes after failed attempts

The [travel rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/5d45ff09859979567a169772f8b1f201bc732f47) correct an early transcription of the Sunken Ruins fare before [implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/302dc30aad1254d1ecf45e904930dc861134c806). The [wilderness contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/5442f4bb80a49aea786cf41ff898b903f8fe11e4) preceded the [new combat and discovery code](https://github.com/Clar17y/PocketRealm-Rattle/commit/fc4753735099df332c779f7c8a1cdc06d4d843af).

Rattle checks [travel charges](../src/lib.rt), [progress credit](../../land/src/lib.rt), [resource decay and XP](../../harvest/src/lib.rt), [boss selection](../../places/src/lib.rt), [combat effects](../../frontier/src/lib.rt) and [cache counts and rarity](../../relics/src/lib.rt) against explicit obligations. Seventeen [deliberate faults](../../checks/controls.py) were rejected. Twelve supplied concrete examples. Equivalent edits passed. Verification does not prove the entire web application, the original game design, the deployment or every transaction.

The first route test needed explicit bounds on the edge count and fare. The first full build lacked checks on the raw XP passed to progression and the paid and used turn bounds passed to the refund rule. We added those checks without relaxing the contracts. One fixture looked for a Windows sibling checkout and one staging test ran before its artwork module was copied. Both now use the complete Linux snapshot. Our first log comparison included live navigation links. We now exclude those links and retain the original fight and journey contents. A malformed world wrapper was reaching legacy HP validation before the reader rejected its incompatible version. The reader now checks the inner version first. Three sets of rejected mutations needed their expected solver diagnostics aligned to the actual output.

The full script ran for 1,131.30 seconds and reached the catalog check after all 93 deliberate faults were rejected. That check looked for the previous eleven-entry table in the page renderer. The renderer now reads the catalog directly. We pinned the previous display rows as a comparison fixture from the [last two-zone version](https://github.com/Clar17y/PocketRealm-Rattle/blob/6441afe2324941cccd1bcfb1143f4e0dcd5ba8ac/realm/app/src/page.rt). The catalog bytes did not change. We resumed from that check using the same verified game and ran both generators, the artwork checks, all six map comparisons and the remaining campaign and reader tests successfully.

We also separated the two gathering form paths. Forest Edge and the later map each allocate local discovery numbers starting at three. A submitted ID from one namespace must never select a resource from the other.

The first successful integrated build took 139.84 seconds. A later build took 69.70 seconds and peaked at 3,029,432 KiB for the measured command. These are incremental builds with shared cached actions. After review we shared the event count and the empty bestiary entry with the underlying libraries, and explained why the wider map replays fights separately. The resulting build took 89.00 seconds, peaked at 3,022,228 KiB and occupied 1,189,784 bytes. We repeated the six comparisons, new and earlier campaign tests and both timing runs. All 219 tests across 25 native targets passed. Workers handled separate catalogs, kernels, original comparisons, screens, storage and measurements. No human corrections were needed. Proof time, build time and engineering effort are distinct.

## Local map timing

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/world_bench.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Paid departure (ms) | 128 | 3.1456 | 3.4116 | 3.0549 | 3.2646 |
| Travel log (ms) | 128 | 0.2632 | 0.3358 | 0.2719 | 0.3511 |
| Free return (ms) | 128 | 3.1604 | 3.3433 | 3.0810 | 3.3576 |
| Map (ms) | 128 | 0.3048 | 0.3799 | 0.2968 | 0.3596 |
| Ready (ms) | 8 | 0.7177 | 0.7797 | 0.6911 | 0.8406 |
| First map response (ms) | 8 | 1.0807 | 2.0481 | 1.0612 | 2.1763 |
| Process elapsed (ms) | 8 | 147.5650 | 152.4905 | 145.2126 | 149.3139 |
| Server peak (KiB) | 8 | 1318.0 | 1324 | 1314.0 | 1316 |

Each run started eight local processes on CPUs 14 and 15. Each process paid for twenty departures from Thornwall, alternating between Haunted Marsh and Whispering Plains. It read the travel log, immediately returned for free, then read the map. The first four cycles were warmups. Every run finished at revision 77 with 57,500 turns, 119 gold and the original random state. The driver checked 41 snapshots per process. These routes measure map handling and local durable saves. They contain no ambushes.

Request timings cover connection through the full response. Process elapsed also includes checks. Memory is the approximate Linux VmHWM. For eight processes, nearest-rank p95 is the maximum. No browser rendering, remote database or real network was included. We did not measure an equivalent TypeScript HTTP deployment.

## Remaining gaps

The [native application](../../app/src/world.rt) still has one local character. The original four gear types affect play. Other equipment is kept by template and rarity and can be moved or discarded. The game exposes newly discovered sites but only resolves the Forest Edge rooms in this revision. Events are discoveries without shared modifiers. The 64 KiB local limit remains in effect. The older starter grants and the limited workshop are unchanged. Database queries without an explicit order use the filtered seed order in the fixtures. The game uses one visible pending group for travel overflow. The original route can additionally create intermediate per-victory records behind the combined result. None of these tests exercises live accounts or multiplayer.
