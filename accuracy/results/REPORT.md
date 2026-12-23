# A verified power call can change a hit

**The native replacement failed the frozen compatibility test.** For a PvP hit score of 121 and avoidance of 163, the [game](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L33-L84) misses on a roll of `0.31268073770273663`. Rattle hits. The two exponents and bases have identical bits.

| Step | Node 24.24.0 | Rattle |
|---|---:|---:|
| Rounded ratio (163 + 5) / 121 | 1.3884297520661157 | 1.3884297520661157 |
| Exponent | 2.4 | 2.4 |
| Power | 2.1981503157085838 | 2.1981503157085833 |
| Hit chance | 0.31268073770273663 | 0.3126807377027367 |
| Roll strictly below chance | No | Yes |

This is [row 24,364](native.json). The roll is exactly 2,816,377,707,607,953 divided by 2⁵³. It lies on the grid of the pinned Node runtime. No particular seed, live encounter or observed incidence is implied.

## How the comparison isolates the error

The [fixture](../reference.mjs) calls the pinned resolver and probability calculator. It reconstructs the intermediate in V8 from normalized scores and the original constants. It checks that the reconstruction gives the actual returned chance. The intermediate is observable in this reconstruction, outside the game API.

For each of four modes the grid contains every integer score pair from 0 through 199, 100 special pairs including negative and extreme scores, and 9,900 fractional pairs. Each of these 50,000 rows has one mixed draw and three probes at the preceding binary64 value, the game's chance and the following value. The mixed set includes 400 explicit roll bounds or out-of-range values. The [independent model](../model.py) uses integer fractions for rounding the arithmetic before and after exponentiation. It checks the entirety of both exact reference grids using the recorded intermediate.

1. On the recorded path, two checked Rattle variants matched every normalized score, ratio, exponent, final chance, mixed roll and all 800,000 decisions. This experiment supplies V8's power as input.
2. On the native path, the [driver](../native.py) removes the power field before invoking either binary. Both Rattle programs produced identical full output. The integer-fraction check also matched the finalizer on their own native powers. All 104 differing powers were one representable binary64 step apart. The final chance differed by one or two steps on 24 rows.
3. All 200,000 mixed decisions agreed. Of the 600,000 directed comparisons, 32 changed across those 24 rows. This grid deliberately overrepresents near-ties. These counts cannot estimate the fraction of real attacks that would change.

| Mode | Power differences | Chance differences | Below | Equal | Above | Pairs with a separating grid roll | Separating rolls |
|---|---:|---:|---:|---:|---:|---:|---:|
| PvP | 25 | 6 | 2 | 4 | 1 | 3 | 3 |
| Open world | 6 | 1 | 1 | 0 | 0 | 1 | 1 |
| Expedition | 31 | 10 | 3 | 7 | 3 | 6 | 8 |
| Boss | 42 | 7 | 2 | 5 | 4 | 6 | 7 |
| Total | 104 | 24 | 8 | 16 | 8 | 16 | 19 |

The below, equal and above columns count changed decisions relative to the three V8 cutoff probes. The last two columns use a different question. [V8 in this Node release](https://github.com/nodejs/node/blob/v24.24.0/deps/v8/src/numbers/math-random.cc#L59-L65) obtains a value on a [53-bit grid](https://github.com/nodejs/node/blob/v24.24.0/deps/v8/src/base/utils/random-number-generator.h#L111-L118). For a chance `p`, exactly `ceil(p × 2⁵³)` grid points compare strictly below it. We calculate both endpoints with integer arithmetic. The [boundary replay](../boundaries.mjs) passed each of the 19 separating inputs and one neighboring grid point on either side of every interval through the actual resolver and the Rattle decision path. Of 67 checks, 19 differed. For example, hit 72 and avoid 92 in PvP also change a decision when given the exact Node threshold, yet no grid value separates those two cutoffs.

The 19 separating combinations use 17 distinct roll values. Expedition rows 109,871 and 119,744 share one separating roll. Boss rows 163,678 and 177,359 share another. Both uses of each roll count because the score inputs differ.

### Accuracy and compatibility

For each differing power we used Python Decimal at both 90 and 150 significant digits, starting from the exact binary64 ratio and exponent. Both high-precision evaluations rounded back to the same binary64 estimate in all 104 comparisons. V8 matched that estimate in 64 cases, Rattle in 40. Rattle was closer in the headline example. This is numerical evidence, without a proof of correctly rounded exponentiation. Even an improvement in accuracy can alter a replay.

## Checked scope and controls

The [frozen specification](../specs/Lib.antt) uses Rattle’s standard model for native power. The proof also covers score bounds, curve parameters, clamping, strict comparisons, guaranteed hits and the unit-draw helper. The [utility grid](reference.json) matched 59,895 rows including 27,225 reversed clamp limits. There were 15,972 generator calls. In the original unit helper a supplied value just below one can be capped at 0.999999999. The same generated value passes through unchanged. A supplied nonfinite roll requests another draw there, while the hit resolver substitutes zero without consuming a draw.

The [controls](../controls.py) include an alternative mode selection and comparison order. Both versions passed six test groups and the checked O3 verdicts. Thirteen separate mutations failed the intended goals twice. They cover score bounds, inverted limits, draw use, the unit cap, curve parameters, argument and ratio reversal, hit equality and the guaranteed result. No proof failure printed a concrete assignment. The diagnostic checker rejected 52 altered logs per run.

## Compute benchmark

All four workers compute the probability from raw scores, including exponentiation. They return normalized scores, clamped roll and hit flag on the mixed grid. The benchmark does not return the probability. Its comparison excludes the three additional threshold probes per row. Neither a matching checksum nor a faster time establishes full compatibility. The table shows median ms per 200,000 decisions with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 16.103 (15.734–16.421) | 18.023 (17.736–18.493) |
| Numeric Node | 7.111 (6.940–7.383) | 8.756 (8.588–8.969) |
| Rust | 3.427 (3.333–3.568) | 3.381 (3.304–3.617) |
| Rattle | 3.114 (3.036–3.288) | 5.201 (5.116–5.333) |

The original game projection took **5.17×** and **3.47×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.28×** and **1.68×**. Rust was faster than Rattle in **21 of 128 ordered** and **128 of 128 shuffled** pairs. The median winner changed from Rattle to Rust when the same rows were shuffled. Input order matters enough here to reverse the native ranking.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 196.667 | 509.179 | 33.487 | 839.556 | 133.11 |
| ordered | Numeric Node | 194.092 | 514.147 | 14.029 | 817.575 | 132.94 |
| ordered | Rust | 0.999 | 28.488 | 3.404 | 67.685 | 21.50 |
| ordered | Rattle | 0.457 | 25.261 | 3.132 | 59.661 | 12.55 |
| shuffled | Game projection | 196.487 | 580.410 | 24.631 | 895.696 | 132.96 |
| shuffled | Numeric Node | 195.827 | 584.679 | 12.312 | 883.278 | 133.00 |
| shuffled | Rust | 0.972 | 28.306 | 3.362 | 67.313 | 21.49 |
| shuffled | Rattle | 0.439 | 25.493 | 5.137 | 59.916 | 12.55 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 932,308,358,592,981. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

The summary covers the four returned fields only. The [native discrepancy data](native.json) contain the full 24 differing cases, including chance and power values, flags and half-open integer grid intervals. Rust was used as a timing control. No claim is made about all Rust probability bits.

## Engineering cost and decision

The [first build](build.json) passed with the existing compiler and disk cache. Library, tests and replay link took 21.25, 19.86 and 18.62 s. The library theorem and replay verdict actions took 3.327 and 5.269 s. The Rust worker compiled in 0.549 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and caches differ. The independent kernel and benchmark authors took about 427 and 79 s including tool waits. Orchestration and review are excluded. No proof repairs were needed for the initial library.

Keep the existing runtime power operation when exact historical replay is required. Passing that intermediate across a language boundary has an unmeasured cost. A compatible native power algorithm would need separate evidence. No game code or live rules were changed.
