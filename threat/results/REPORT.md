# Rebuilding threat without timers changes the target

A has zero threat and B has 750. In round one A uses a two-round taunt. The boss targets A and the end-of-round timer drops to one. What happens next depends on which fields survive the round boundary.

| Isolated scenario | Boss targets, rounds 1–4 | A’s threat after each tick | A’s remaining timer after each tick |
|---|---|---|---|
| Keep the whole table | A, A, B, B | 500, 0, 0, 0 | 1, 0, 0, 0 |
| Restore scores only | A, B, B, B | 500, 500, 500, 500 | 1, 0, 0, 0 |
| Taunt again in round 2, keep the table | A, A, A, B | 500, 1,000, 500, 500 | 1, 1, 0, 0 |
| Taunt again in round 2, restore scores only | A, A, A, A | 500, 1,000, 1,000, 1,000 | 1, 1, 0, 0 |

The [fixture](../boss.mjs) calls the pinned [boss resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossRoundResolver.ts#L151-L161) with two synthetic players and a single-target physical attack. It uses the pinned taunt and defend definitions, fixed damage and fresh participant resources for each call. B always defends. A defends whenever it does not taunt. We vary only A’s second action and how the threat table is supplied. These are controlled resolver calls, not four full service requests.

The [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/threatSystem.ts) adds 500 with every taunt and replaces the timer. The [target selection](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossRoundResolver.ts#L240-L249) precedes the [tick](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossRoundResolver.ts#L301-L309). Expiry removes 500 once. Rebuilding a table from scores alone drops the countdown, so even a single bonus can survive. With the full table a second application before expiry adds another 500. Only one 500-point removal occurs when the refreshed timer reaches zero.

## What the callers carry

* The [boss service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L239-L250) initializes a new table and assigns each saved threat value. Its [automatic next-round signup](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L385-L406) copies threat without the countdown.
* A [manual expedition round](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L405-L418) also rebuilds from scores and [writes back the numeric threat](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L465-L486). The [automatic loop](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L608-L617) instead passes the returned table to its next iteration.
* In a separate one-point minor heal, the actual boss resolver returned 0.5 threat. The [boss participant field](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L990-L1009) is an integer. The [expedition field](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L1294) is floating-point. The boss service [passes the numeric result](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounter/resolution.ts#L339-L348) onward. This establishes a type-boundary question. No database test establishes whether a fractional write is accepted, rounded or rejected.

A decision about refreshing, stacking or preserving the timer belongs to the game. The port preserves observed helper behavior. It does not silently choose a new expiry policy.

## Which decisions change?

The [sample](reference.json) has 100,000 four-entry tables, 43,010 directed and 56,990 mixed. It contains 21,505 duplicate-ID cases, 24,518 commands with absent actors and 13,058 taunt applications onto active timers. There were 8,293 odd-heal applications. These inputs deliberately stress edge cases. A zero-duration direct call still adds 500 in the helper. Both round resolvers check for positive durations before invoking it.

Comparing successive reads alone would mix the action with changes to who is alive. The [independent model](model.json) instead changes one condition at a time and holds the appropriate live set fixed.

| Comparison | Target changes out of 100,000 |
|---|---:|
| Break ties in favor of the last entry before the action | 14,215 |
| Skip the command at the second read | 3,998 |
| Skip expiry and timer decrement at the third read | 14,206 |
| Erase all timers at the second read | 11,281 |

The second grid has 8,209 rows. The first sixteen reproduce the four linked scenarios above, followed by the odd-heal case. The remainder include lengths 0 through 32 and a 4,096-entry table. The independent model and both checked implementations matched the three target IDs and every updated and ticked row. The previously shown outcomes are synthetic examples. Frequency in play is unknown.

## Proof and challenge results

The [half-unit representation](../CONTRACT.md) keeps odd heals exact. An update from the declared starting range requires at most 34 bits of half-unit threat. A live score starts at one and adds the current half units. An active taunt adds 2³⁴ **to the selection key only**, putting it above every eligible non-taunter. A non-live entry scores zero. Updating a candidate only on strict improvement keeps the first maximum. The [loop invariants](../proofs/Invariants.antt) preserve the meaning of the unprocessed suffix and bound the selected index by the number visited. No positive score means no target.

Seven native groups passed. Both variants matched their checked O3 verdicts and all output bytes. The alternative reverses the order of two independent tests and guards subtraction explicitly. Twelve [deliberate faults](../controls.py) failed the expected obligations twice. Taking the last matching ID or last tied score broke the respective loop invariants. The others changed initialization, damage, healing, matching, duration replacement, expiry time, bonus removal, timer decrement, taunt priority or live filtering. The solver supplied explicit assignments on eight of the twelve faulty builds. A failed obligation without a witness is evidence of a rejected proof attempt.

## Compute benchmark

Each case includes three target selections, one command, one tick and stores for the intermediate and final entries. The [game wrapper](../game.mjs) builds string IDs, initializes rows, checks initial values, forms sets and copies state. Numeric Node and Rust use four-entry numeric layouts. Rattle uses variable-length slices, preallocated outputs and reusable score buffers. Its adapter checks each row against every ID to combine duplicate life masks, which scales quadratically even though the two verified searches themselves are linear. This setup excludes the boss resolver, database and variable-length stress test. The table shows median ms per 100,000 four-entry tables with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game functions | 151.059 (148.315–154.622) | 154.318 (152.005–158.089) |
| Numeric Node | 7.336 (7.233–7.601) | 8.831 (8.635–9.181) |
| Rust | 4.404 (4.345–4.556) | 5.340 (5.245–5.586) |
| Rattle | 4.253 (4.151–4.405) | 4.645 (4.522–4.979) |

The game functions took **35.52×** and **33.22×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.72×** and **1.90×**. Rust had the lower time in **29 of 128 ordered** and **12 of 128 shuffled** warm pairs. Rattle had lower medians in both orders, but the ordered quartiles overlap. In this run the Rattle worker also had higher peak memory than Rust. Data representation and adaptation account for much of the apparent advantage over the game functions.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game functions | 117.222 | 38.827 | 339.777 | 607.623 | 139.93 |
| ordered | Numeric Node | 117.543 | 39.740 | 51.808 | 322.249 | 125.13 |
| ordered | Rust | 0.879 | 14.508 | 4.429 | 67.138 | 20.00 |
| ordered | Rattle | 0.439 | 25.677 | 4.172 | 63.774 | 27.67 |
| shuffled | Game functions | 116.263 | 42.535 | 310.887 | 582.314 | 139.98 |
| shuffled | Numeric Node | 116.973 | 39.093 | 19.411 | 302.871 | 125.65 |
| shuffled | Rust | 0.890 | 14.949 | 5.251 | 68.115 | 20.00 |
| shuffled | Rattle | 0.430 | 27.463 | 4.534 | 66.753 | 27.73 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 305,691,475,425,967. All nineteen integer outputs contribute to each row’s checksum. All 168 output files matched in full. [Raw data](timing.json) and [reader](check.py).

### Engineering cost

The [build record](build.json) uses a prebuilt compiler and local action cache. The initial attempt stopped at 17.69 s because the coupled test helpers did not communicate the bounds required by the priority function. Correcting test contracts let the unchanged library build in 16.49 s. Tests took 19.69 s. After consolidating the guards for first-match updates and timer replacement, the library, tests and link took 16.15, 17.37 and 15.95 s. The library theorem and verdict actions took 3.331 and 5.236 s. Rust compiled in 0.599 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The build scopes differ.

The kernel worker took about 463 s including checks and the comparison worker 82 s. These measurements exclude orchestration, review and any production changes. There is no general result about scaling to larger raids or player-visible latency.
