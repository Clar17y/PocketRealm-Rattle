# The last action can cost stamina even when it never happens

A fighter selects Devastating Blow and has one HP. The other fighter wins initiative on a tie. A normal hit of ten gets the channeling bonus and deals 15. The battle is over, but the losing fighter still pays 35 stamina. The [last log entry](reference.json) shows 100 stamina. The returned state has 65.

The [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts#L202-L267) charges the second action before checking for a knockout. Reversing initiative and selecting Minor Heal instead leaves the defeated fighter with 80 mana even though no heal executes. In 717 of 2,048 battles, only one fighter acted in the last round. In **306** of those, the resource balances in the final log differ from the returned state. A zero-cost second action can hide this distinction.

## Comparing whole battles

Each input has two fighters and a tape of 802 draw codes in thousandths. Two establish initiative. An unblocked attack uses up to four more for the d20, hit check, damage and critical. A natural one or twenty skips the hit draw. A blocked attack consumes none. The replay records draws used, outcome, round count and A’s damage total, followed by fourteen numbers for every completed round. They cover both chosen actions, execution flags, damage including ticks, actual healing, HP, stamina and mana. Terminal balances use the returned state.

The [main grid](../reference.mjs) has ten examples, 24 die and threshold combinations, every ordered pair of fifteen first-slot choices under two initiative orders and 1,564 seeded battles. The [Python model](../model.py) uses an ordered dictionary for effects. Rattle uses per-effect timers and insertion stamps. Both checked implementations matched the original projected bytes for **79,895 rounds** and **64,514 draws**. Neither program receives the expected outcomes. The game fixture separately checks both other damage buckets, resource attribution and potions consumed.

| Original grid observation | Count |
|---|---:|
| A wins / B wins | 741 / 762 |
| 100-round timeouts / simultaneous deaths | 542 / 3 |
| A acts first, including 303 initiative ties | 1,065 |
| Poison ticks / positive regeneration ticks | 3,824 / 5,505 |
| Critical hits / positive leech heals | 513 / 585 |

A Life Drain with raw damage 60 against a channeling target with one HP dealt 90 and healed its caster by 22. Limiting leech to the target's remaining HP changes 74 battles. Skipping the second charge changes 306. Early clamping and moving refreshed effects each change five battle records. **None of those four individual variations changed a winner on the main grid.**

## Two cases that do change the winner

We then constructed 1,920 additional battles, spanning 6,131 rounds. The first 600 vary initial HP and a fixed damage amount. The next 1,320 vary opening hits, a critical hit and the closing attack. Both verified programs matched the pinned game on the entire supplemental grid. The altered behaviors below are separate [model runs](model.json) with the same tapes. We changed no game rules.

### Row 106, letting a negative intermediate stand

B starts with six HP and casts Regeneration. A acts first. Venomous Strike deals five and queues six poison damage. The [effect loop](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateEffects.ts) applies poison and then heals eight before checking death.

| Rule | B after hit | After poison | After healing | Round two |
|---|---:|---:|---:|---|
| Original | 1 | −5 | 3 | A deals six and wins |
| Clamp after each tick | 1 | 0 | 8 | B survives on two, deals 50 and wins |

The early clamp changed **215 outcomes from A to B** across the two supplemental sets.

### Row 724, refreshing an effect in place

At full HP, healing first leaves less room for recovery. In round two A refreshes poison while B’s earlier Regeneration is active. Updating the existing entry preserves the poison-first order. Removing the entry and appending it makes healing happen first.

| Rule | B after round 1 | Round 2 | Round 3 | Round 4 |
|---|---:|---:|---:|---|
| Original | 100 | 100 | 6 | B survives on three and wins |
| Move refreshed effect to end | 100 | 95 | 1 | A wins before B acts |

Moving refreshed effects changed **122 outcomes from B to A**. These are targeted demonstrations, with no estimate of frequency among players. The [fixture](reference.json) records both input prefixes and the original rounds, with remaining draw codes fixed at 500.

## Compute benchmark

The game path runs the original resolver, creates its objects, effects, log entries and messages and projects them into integers. The three numeric paths write the same fields directly. Inputs and output buffers are prepared before each timed series. The table shows median ms per 2,048 battles with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 139.421 (138.268–141.027) | 142.365 (140.656–145.155) |
| Numeric Node | 6.704 (5.845–7.038) | 6.289 (5.796–7.092) |
| Rust | 2.283 (2.219–2.380) | 2.356 (2.288–2.478) |
| Rattle | 3.244 (3.180–3.377) | 3.357 (3.268–3.555) |

The game path took **42.98×** and **42.40×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.07×** and **1.87×**. Rust beat Rattle on **128 of 128 ordered** and **127 of 128 shuffled** passes, with about 30% lower median time in both orders. The packed Node control is much closer to both native programs than the original object and log path. Representation and required work account for much of the difference.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Only the game mode loads the pinned game code using Git. Numeric Node has no game import. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 229.034 | 52.530 | 302.336 | 644.509 | 136.99 |
| ordered | Numeric Node | 26.711 | 34.017 | 79.703 | 223.937 | 101.89 |
| ordered | Rust | 0.837 | 13.738 | 2.244 | 52.238 | 16.25 |
| ordered | Rattle | 0.433 | 20.287 | 3.114 | 40.382 | 24.02 |
| shuffled | Game projection | 233.343 | 51.466 | 326.175 | 675.609 | 136.16 |
| shuffled | Numeric Node | 26.711 | 33.425 | 47.038 | 173.199 | 99.86 |
| shuffled | Rust | 0.883 | 13.672 | 2.190 | 51.513 | 16.25 |
| shuffled | Rattle | 0.424 | 19.863 | 3.195 | 39.679 | 24.19 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 30,044,506. Each checksum sums the integer outputs excluding row IDs. All 168 full output files matched byte for byte. [Raw data](timing.json) and [reader](check.py).

The [second run](repeat.json) used identical binary and source hashes. Warm medians were Rust ordered 2.289 ms, Rattle ordered 3.195 ms, Rust shuffled 2.337 ms and Rattle shuffled 3.252 ms. Rattle finished sooner in the first run’s fresh-process totals despite slower warm computation and higher peak memory than Rust. That reversal includes parsing, output formatting and shutdown.

## Proof boundary and engineering cost

The [kernel](../src/lib.rt) checks individual decisions and transitions, including both possible tick orders, simultaneous death and the round limit. The alternate combines fallback and channel branches and reverses the refresh predicate. The linked binaries passed O3 whole-program checks with fallback disabled. [Sixteen deliberate faults](../controls.py) each reached the intended failed goal twice, including an inclusive hit boundary, a lost piercing reduction and a late timeout. The diagnostic checks refused 64 damaged records per run. Thirteen malformed or out-of-range inputs were also refused by the replay.

The [build record](build.json) uses the installed compiler and cached dependencies. The library took 21.15 seconds, seven test groups 20.69 seconds including their build, and the link 17.90 seconds with peak memory 1,419,492 KiB. The library, test and replay theorem actions took 3.56, 5.68 and 4.64 seconds. The verdict action took 5.21 seconds. Actions can overlap. Rust compilation took 0.30 seconds during the first benchmark and has no matching theorem stage.

The kernel author reached a usage limit after the successful build. We confirmed the test log and source identity before using the files. Separate adapter and benchmark tasks produced code but could not start the Linux lab. The host ran the checks directly. The three tasks took about 360, 236 and 225 seconds respectively, including tool waits. Their durations exclude host work, model construction, reporting and review. A fixture error in output preallocation was corrected before accepting the first grid. No human repair was required.

The [contract](../CONTRACT.md) covers fixed physical base style, two unconditional slots per fighter, empty inventory, fifteen action codes and a hit score pair giving exactly one half. Arbitrary score curves have [known compatibility issues](../../accuracy/results/REPORT.md). Verification of individual numerical steps does not establish a theorem over every battle trace, log entry or live resource write. Replacing the real resolver would also require the remaining actions, target rules, inventory, attribution, effects and public log format. [Reproduction](../README.md).
