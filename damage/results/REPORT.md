# A critical hit decided by addition order

The [pinned bonus helper](../../bonuses/README.md) selected critical chance four times on legendary gloves. We passed its actual result through the player builder and the [combat calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts). Changing only the order of the amount draws moved the critical threshold across the recorded roll of 0.24.

| Amount draws in order | Stored bonus | Threshold after adding 0.05 | Critical | Final damage |
|---|---:|---:|---|---:|
| 0.5, 0.99, 0.99, 0.99 | 0.19 | 0.24 | No | 100 |
| 0.99, 0.99, 0.99, 0.5 | 0.19000000000000003 | 0.24000000000000005 | Yes | 150 |

Melee level 50, equipment attack 150 and zero strength give attack 200 and an inclusive damage range of 41 to 105. A draw of 0.91 gives 100. Both trials use zero defence and no critical damage bonus. The strict comparison misses the critical at equality. The next threshold gives the default 1.5 multiplier. The [fixture](../reference.mjs) records both rows and a [native test](../src/tests.rt) uses the corresponding bonus bits. These are deliberately supplied rolls. The study does not measure their live frequency or whether a particular generator emits 0.24.

A second pair of gloves selected critical **damage** four times. With the same attack, damage roll and a critical draw of zero, amount draws `[0, 0, 0.5, 0.8]` produce a stored bonus of 0.53. The multiplier is 2.0300000000000002. Reversing those draws gives 0.5299999999999999 and a multiplier of 2.03. The respective integer results are **203 and 202**. This pair uses the pinned item helper, player builder and final damage function too. It is outside the timed rows.

## Two ways to change damage

* Moving the critical floor after armour changed 7,636 of 200,000 results. With raw damage one, multiplier 2.5 and defence 0.5, the game first floors 2.5 to two. Mitigation then leaves just under two, which floors to one. Delaying the first floor gives two.
* Exact rational mitigation changed 667 of 193,664 strikes with nonnegative integer defence. For raw five, multiplier 2.5 and defence 500, the critical floor gives twelve. Multiplication by the rounded value of `1 - 500 / 600` gives 1.9999999999999996. The game returns one. Exact `12 × 100 / 600` gives two.

Both comparisons change one rule at a time. The [independent Python model](../model.py) rounds intermediate operations with integer fractions and computes the rational control by integer division. The [saved reference](reference.json) and [model](model.json) agree on both counts.

## Coverage

| Grid | Rows | What matched |
|---|---:|---|
| Player | 100,002 | Scaling selection, current and maximum HP, attack, accuracy, defences, dodge, evasion, low and high damage, speed, magic flag and both bonus bit patterns |
| Mob | 50,000 | Independent HP overrides, combat fields, damage bounds and magic flag |
| Strike | 200,000 | Die, initiative, raw roll, critical flag, multiplier and reduction bits, avoidance, normal and final damage |
| Supplementary strikes | 130 | All 128 sign combinations for seven zero-valued floating inputs and the two critical damage examples |

There were 58,104 requests with player HP above the cap. The builder clamped them. In 18,458 mob results current HP exceeded the maximum because the two overrides are independent. The fallback skill selection kept melee in 100 ties and ranged in 45 ties with magic after melee lost. Among the strike rows, 31,739 were directed, 101,364 were critical and 7,202 draws equalled the critical threshold. The game consumed four draws in every strike, including singleton damage ranges. Missing and nonfinite values were probed separately in the caller.

The checked [specification](../specs/Lib.antt) uses Rattle’s integer and binary64 models. The replay binds exact unsigned fields and floating bits. String and object handling, the random source and skill lookup in the original TypeScript remain outside the proof. The fixture compares player and per-action helpers on the same inputs. Only the coupled examples feed real equipment results through to the final strike. Most rows vary the individual inputs independently. No service or database was used.

### Negative zero

An initial comparison missed a real bit difference. JavaScript’s `Math.max(0, -0)` yields positive zero. The pinned [Rattle maximum](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/core/specs/Numbers/F64/Plain.antt) keeps the second operand on equality. Both original checked programs gave negative zero for reduction at negative zero defence. The damage was the same. The original wire reader also rejected a negative zero draw.

The [adapter](../replay/src/main.rt) now maps both signs of zero to positive zero for defence and draws. It preserves the signed bonus bits. The frozen kernel and predicate are unchanged. Calling the bare kernel with negative zero defence still gives a signed reduction different from JavaScript. The compatibility result includes this explicit input conversion. Both linked programs were retested with the extra cases, and timings were repeated with the updated binary.

## Challenges

The [alternate](../controls.py) uses a disjunction to compare the candidate skills and an explicit branch for minimum damage. Both implementations passed the nine test groups and all four O3 replay comparisons. Twelve single edits failed the expected proof obligations in an initial challenge and again in each of the two complete verification runs. They changed style priority, tie handling, accuracy rounding, player HP, mob overrides, inclusive width, critical equality, negative armour, the critical floor, minimum damage, avoidance and the initiative draw.

The verifier exhibited assignments for the changed accuracy rounding and the clamped mob override. A template at zero HP and an override of one already distinguish the latter. The other failures establish unsatisfied obligations without a printed assignment. The checker requires the exact function, goal set and solver evidence. The [diagnostic test](../../measure/diagnostics.py) damages each log four ways. It refused 48 altered samples per run, including a changed proof obligation. The first two sets were checked separately before the test became part of the verification script.

## Compute benchmark

Every worker processes four recorded draws per strike. The game projection calls the original functions with a synchronous replacement for the random source and assembles nine results. It also checks the draw count. The three numeric workers compute directly and reuse output buffers. Rust uses 32-bit integers for the die, initiative and raw hit. Rattle widens those fields to 64 bits to accommodate its general float conversion bound. All grid values fit both. The table shows median ms per 200,000 strikes with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 19.591 (18.893–20.224) | 20.335 (19.769–20.866) |
| Numeric Node | 4.076 (3.973–4.226) | 4.626 (4.512–4.822) |
| Rust | 2.094 (2.060–2.171) | 2.256 (2.220–2.325) |
| Rattle | 2.321 (2.268–2.467) | 2.550 (2.513–2.610) |

The original game projection took **8.44×** and **7.97×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.76×** and **1.81×**. Rust was faster than Rattle in **119 of 128 ordered** and **120 of 128 shuffled** comparisons. There were no ties. The native implementations both beat numeric Node on the median. This comparison cannot attribute the gain to proof checking.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 192.447 | 1276.693 | 35.218 | 1644.485 | 184.29 |
| ordered | Numeric Node | 194.842 | 1277.866 | 8.318 | 1619.304 | 184.21 |
| ordered | Rust | 0.932 | 96.697 | 2.064 | 152.972 | 48.07 |
| ordered | Rattle | 0.466 | 60.277 | 2.334 | 108.198 | 26.32 |
| shuffled | Game projection | 197.026 | 1289.506 | 38.223 | 1666.967 | 184.50 |
| shuffled | Numeric Node | 197.070 | 1287.131 | 8.826 | 1633.678 | 184.23 |
| shuffled | Rust | 0.933 | 96.870 | 2.232 | 155.542 | 48.01 |
| shuffled | Rattle | 0.454 | 61.380 | 2.541 | 109.913 | 26.33 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 707,424,773,190,494. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

The fresh-process winner was Rattle on both orders. Node spent over a second parsing the decimal bit patterns. Parsing choices and layouts materially affect this result. A live in-process game would already have those numbers.

## Development cost

With the existing compiler and shared action cache, the [first library and tests](build.json) took 22.37 and 20.00 s. The first implementation passed eight groups. Simplification used the built-in maximum and added the glove regression. The final library, nine test groups and O3 replay link took 16.61, 17.84 and 18.24 s. The first link took 17.18 s. The library theorem action took 3.633 s and the final replay verdict action took 5.280 s. The first kernel needed no proof repairs.

The Rust comparison worker took 0.661 s to compile with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Its build scope and caches differ. The independent kernel author took about 411 s and the benchmark author 99 s. Those durations include tool waits and exclude orchestration and review. The numerical core can be used for offline comparisons. Live integration would still need agreement on input normalization, draw order and how to join stats with later combat phases.
