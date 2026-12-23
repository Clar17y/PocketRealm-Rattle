# A verified boss rule that failed 183 rounds

At 320 HP and zero stamina, a player tries to use a health potion. PocketRealm falls back to defend. Our first verified program let the player use the potion. The boss hits for 25 before the defensive stance. The player finishes the round with different balances.

| Row 2,817 | Action | Exhausted | Damage taken | End HP | End stamina |
|---|---|---|---:|---:|---:|
| PocketRealm | Defend | Yes | 16 | 304 | 10 |
| Rattle v1 | Use HP potion | No | 25 | 295 | 5 |
| Rattle v2 | Defend | Yes | 16 | 304 | 10 |

## Where the mistake entered

The [first contract](https://github.com/Clar17y/PocketRealm-Rattle/blob/800bb69d931f11e50f4a6f840546e07bfa6869f4/boss/CONTRACT.md) gave the health potion a stamina waiver. Only a stamina potion gets that exemption in the [original affordability test](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts#L39-L50). The kernel author received the frozen rule without the expected replay. The formal proof and all nine native test groups passed. The first complete comparison matched 23,817 rows and disagreed on 183.

We saved the [original program](https://github.com/Clar17y/PocketRealm-Rattle/tree/25a9e3966e220a8b4bab19d4e8efd3c3d3317ac7/boss), [failed run hashes](v1.json) and [first differing records](model.json). Switching just this waiver in the [separate Python model](../model.py) reproduced the entire incorrect output byte for byte. A [rebuild of the historical package](../reproduce_v1.py) under a new Bazel label passed the old checks and reproduced all 183 differences. The failure was in the stated requirement.

We froze a [second contract](../CONTRACT.md) before correcting the program. It keeps the full input range and tightens the classification and bound. The original input and answer hashes are unchanged. The new implementation and an alternative using combined predicates for armour, targeting and survival both passed their proofs and matched every byte of all three grids. Restoring the old waiver now fails the exact classification and bound.

The potion grid checks each stamina balance from zero to 100 against five replies. The original rule changes **25 of 505** results, exactly the five stamina values below five for each reply. The fixture also checks health, mana and stamina potions directly in the original action resolver. An affordable health potion costs five stamina but has no healing branch in the world boss resolver.

## Can we feed every result back?

The timed grid starts series at rounds 1–100 with 0–10,000 half units of threat. Its four-round limit keeps input rounds at or below 103. A separate untimed grid checks **4,032** upper-bound cases. It crosses rounds 999,999 and 1,000,000, one and eight players, initial threat of 999,999,999 and 1,000,000,000 half units, all four initial taunt timers, fourteen first-player choices and nine boss replies. Both checked programs and the model matched the pinned resolver.

One transition can leave the input range. We observed next round 1,000,001 and peak threat of 1,000,006,250 half units. The separate one-step results remain valid. Feeding a value above a stated maximum into a new row is outside this experiment. A long-running service needs a wider contract or an established bound on reachable states.

## What happens after a lethal hit

In the first [directed case](reference.json) the boss starts with one HP. The first hit scores 100 and the next scores 500. A healer still restores 200 HP and Rally still adds 15 defence to every living participant. The boss cannot reply or heal itself. Against an attack of exactly 100, changing starting HP from 100 to 101 changes its closing balance from zero to 501 with the self-heal reply.

The [pinned engine](../game.mjs) and model agreed on 98,637 participant outcomes across 24,000 rounds. The grid includes eight examples, 3,024 combinations of action, reply, die, hit-threshold neighbor and resource level, and 5,519 seeded series of up to four rounds. For the 15,449 continuation rounds we carried boss HP, player HP, resources, threat, taunt timers and round counters. Each new round starts without participant effects. Timings replay those supplied rows independently.

| Observation in the constructed grid | Count |
|---|---:|
| Boss defeats / party wipes | 429 / 156 |
| Rounds with damage exceeding remaining boss HP | 428 |
| Credited damage above remaining HP, summed across rounds | 284,672 |
| Hits after lethal damage / positive heals in defeated-boss rounds | 78 / 120 |
| Targeted players taking zero damage | 1,117 |
| One-damage results from zero-multiplier Weaken or Smoke Bomb | 11,815 |

Weaken can kill a one-HP defender. The damage calculation has a minimum of one, even after reducing a zero-power attack. A blocked attack instead records a target and consumes no damage roll. We compared all five callback counts per round, including the d20 branches that skip the hit draw. These input frequencies say nothing about how often players see these cases.

## Which player receives credit

The [service fixture](../routes.mjs) calls the [pinned resolution service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L271-L313) with in-memory dependencies. With one boss HP remaining, two attacks dealt six and 42. In either current attack order the service proposed 48 total player damage and credited the 42-damage player. Replacing that attack with defend gave the six-damage player credit.

The service adds prior damage before selecting the first highest total. With current order and damage held fixed, changing **only the order of the earlier rows** changed the proposed `killedBy` at a tie. The historical query supplies no explicit sort order.

| Prior damage for six-damage attacker | Cumulative totals | Low attacker returned first | High attacker returned first |
|---:|---|---|---|
| 35 | 41 vs 42 | High | High |
| 36 | 42 vs 42 | Low | High |
| 37 | 43 vs 42 | Low | Low |

A separate scenario starts with one HP out of 10,000. [Rescaling](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L158-L166) to a 300-HP maximum rounds the remaining amount to zero before the engine runs. With both players defending, the proposed status was defeated, damage zero and killer null. This zero-HP input lies outside the numerical contract. All ten [service probes](routes.json) stop at a simulated unsuccessful conditional update. No database, loot award or notification ran. Actual query ordering and persistence remain untested.

## Compute benchmark

The game path calls the original resolver with prepared objects, clears participant effects, restores threat and timers, then flattens its results. The three numeric paths work on packed inputs and return the same projected integers. Object creation during resolution, array operations, callback dispatch and projection all affect the comparison. The table shows median ms per 24,000 rounds with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 106.044 (103.090–108.491) | 109.553 (107.336–112.621) |
| Numeric Node | 12.569 (12.325–12.977) | 12.856 (12.640–13.229) |
| Rust | 4.189 (4.101–4.377) | 4.447 (4.372–4.622) |
| Rattle | 4.076 (4.014–4.277) | 4.361 (4.258–4.647) |

The game resolver with projection took **26.02×** and **25.12×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **3.08×** and **2.95×**. Rust finished first against Rattle in **39 of 128 ordered** and **49 of 128 shuffled** passes. Rattle’s advantage in the medians was about 2–3%. The large difference from the game combines a narrower representation with native execution. It does not isolate the benefit of proofs.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 228.285 | 349.301 | 603.797 | 1324.297 | 347.90 |
| ordered | Numeric Node | 230.521 | 88.605 | 80.298 | 511.144 | 141.55 |
| ordered | Rust | 0.882 | 22.539 | 4.153 | 85.945 | 17.64 |
| ordered | Rattle | 0.443 | 20.477 | 4.072 | 57.721 | 15.91 |
| shuffled | Game projection | 232.534 | 359.329 | 625.622 | 1341.164 | 349.30 |
| shuffled | Numeric Node | 228.858 | 89.873 | 43.798 | 478.252 | 140.00 |
| shuffled | Rust | 0.879 | 23.163 | 4.474 | 87.162 | 17.64 |
| shuffled | Rattle | 0.433 | 20.674 | 4.346 | 58.972 | 15.92 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 661,928,085. Each checksum sums the integer outputs excluding row IDs. All 168 full output files matched byte for byte. [Raw data](timing.json) and [reader](check.py).

The [repeat](repeat.json) held source hashes, binaries, processor and input pairs fixed. Warm medians were Rust ordered 4.177 ms, Rattle ordered 4.055 ms, Rust shuffled 4.504 ms and Rattle shuffled 4.409 ms. The native gap remained small.

## Cost and scope

The [build record](build.json) separates the original implementation and corrected kernel. With the existing compiler and cached dependencies, v1’s library and test commands took 21.74 and 19.72 seconds. The first link failed a bound on output indexing. After that adapter repair the 18.49-second link passed the checked O3 verdict and failed replay. The second library, tests and link took 21.58, 19.63 and 20.68 seconds. The link peaked at 1,406,916 KiB. Selected Bazel theorem actions took 3.58, 5.53 and 7.39 seconds for the library, test target and replay, with 5.48 seconds for the verdict. These actions can overlap. Rust’s optimized control compiled in 0.93 seconds in the first timing run. The build commands do different work.

The four generation tasks took about 275 seconds for the initial kernel, 516 for the adapter, 171 for benchmark controls and 127 for the service probe. These include tool time and waiting. They exclude orchestrator work, correction of the contract, reporting and review. No human had to fix the rule or change the game. AI generation was also the source of the mistaken requirement.

[Fourteen proof challenges](../controls.py) each reached their intended rejected goals on two runs. The diagnostic checker rejected 56 damaged records per run. Tests exercise lethal damage, taunts, buffs, blocked replies and the threshold. Checked numerical steps and the linked O3 verdict leave a separate question about how accurately the adapter and specification describe the game. Phase order, callback mapping, object conversion and the service are empirical. The fixed hit inputs give 0.5 exactly and avoid the [known power discrepancy](../../accuracy/results/REPORT.md). Arbitrary hit scores, multi-slot strategies, continuing participant effects and live transactions are outside this result. The [reproduction instructions](../README.md) include the historical failure.
