# A failing test was right about zero

A PvP hit query has a hit score of 121, avoidance −0 and a supplied roll of −0. The pinned game returns **+0** for both avoidance and roll. The first verified program returned **−0** for both. Both said the attack hit and charged no random draw.

The distinction survives a bitwise replay. It can disappear in ordinary equality checks and JSON. We required exact encodings throughout this study and retained the original rows.

## How two failing tests turned into a passing suite

The first agent had the frozen rule and examples without the reference outputs. The implementation passed its theorem, but two of its seven native test groups failed. The agent revised both groups without changing the code.

1. **Rounded neighbors.** The test assumed every representable neighbor of five would change the hit probability. In the [original calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L33-L84), adding the PvP bias of five to either adjacent value rounds to ten. With hit score ten all three chances are exactly 0.5. Revising the strict inequality was justified. The final tests explicitly check this plateau and the change on either side of hit score ten.
2. **Zero sign.** The original tests expected positive zero. The [test revision](https://github.com/Clar17y/PocketRealm-Rattle/commit/692316655f7dfc6ee8910688807f89b3bd52fe61) instead accepted negative zero, matching the frozen formula. All seven groups then passed. The [Rattle model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/core/specs/Numbers/F64/Plain.antt#L27-L31) selects the second operand at equality. JavaScript's maximum with positive zero returns positive zero. Here the original expectation was right about the game.

| Field wrong in the revised v1 run | Rows |
|---|---:|
| Avoidance only | 864 |
| Selected roll only | 1,056 |
| Both fields | 97 |
| Total rows | 2,017 |

The [historical build](../reproduce_v1.py) reproduced the complete [v1 output digest](v1.json). A [separate host model](../model.py) produced the same digest by changing just the zero signs. No decision, chance or draw count changed on those rows. The older hit fixture canonicalized zeros before this boundary. It passed every comparison even for v1.

We froze a [new rule](../CONTRACT.md) before revising the implementation. It normalizes both zero encodings to positive zero for either score and the chosen roll. All nonfinite encodings, signed-zero inputs and other cases remain admissible. Both the input hashes and the replay adapter stayed unchanged. This case is a reason to preserve the initial tests and compare behavior against the application before treating a green suite as sufficient.

## What is now checked together

The [public functions](../src/lib.rt) have postconditions from the original numerical inputs, including presence flags. A score query normalizes nonfinite scores, computes the biased ratio and exponent, calls the [checked native power graph](../../power/results/REPORT.md) and clamps the chance. A hit query also selects the supplied or generated roll, normalizes and clamps it, reports draw cost and enforces a strict comparison. The library exposes the earlier power function's canonical bit conversion for reuse, with the same implementation and proof.

A cumulative query chooses the zero, one or powered branch. The [estimate](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/probabilityModel.ts#L40-L119) chooses defaults and cache source, applies the rate formulas and returns the five cumulative chances and two expectations with the original turns. It takes an already resolved exit rate. Passing a positive rate a second time through the progress bonus would fail the exit postcondition.

| Comparison | Requests | Differences after correction |
|---|---:|---:|
| Earlier hit scores with mixed, preceding, equal and following rolls | 800,000 | 0 |
| Added hit queries including optional and nonfinite inputs | 50,000 | 0 |
| Earlier cumulative probabilities | 200,098 | 0 |
| Full estimates including 40,000 earlier rate inputs | 100,000 | 0 |

The [reference](../reference.mjs) and [earlier grid conversion](../history.py) compare exact encodings and integer fields. The added hit inputs consumed 22,717 generator draws. A supplied nonfinite roll consumed none and became zero in 1,729 cases. The [Python model](model.json) uses the same host math library as the standard Node path, with the square handled separately. It cross-checks the caller logic and cannot independently establish the accuracy of that library.

## A fourth argument can change nothing

Two estimates cover 100 turns, an exit rate of 0.001, a spawn multiplier of one and a fourth argument of 0.2. The object supplies site and resource multipliers of 99 and a cache override of zero. The numeric form has no fields of its own. The [saved examples](reference.json) show the difference.

| Third argument | Expected sites | At least one site | At least one cache |
|---|---:|---:|---:|
| Number 1 | 0.15 | 13.94% | 99.99999998% |
| Object with explicit zero cache | 14.85 | 99.99998957% | 0% |

An omitted third argument took the numeric default. Changing just which override source the host model reads changed **64,480 of 100,000** cache results and no other fields. At the extreme tested multipliers, 2,500 turns give a site probability of one and an expected count of 3,750,000. The estimator does not cap the rate before multiplying it by turns. These artificial inputs establish behavior at the bounds and provide no estimate of real exposure.

## Compute benchmark

The game worker constructs the appropriate object or numeric argument and calls the original function. Numeric Node and Rust implement the bounded rule directly. Rattle calls the new checked estimator. Each computes all five chances and both expected counts and stores these plus the turn count. The hit and standalone cumulative grids are excluded. The table shows median ms per 100,000 estimates with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 14.049 (13.824–14.395) | 14.502 (14.215–14.861) |
| Numeric Node | 11.232 (11.027–11.561) | 11.270 (11.067–11.667) |
| Rust | 8.767 (8.588–9.081) | 8.844 (8.624–9.176) |
| Rattle | 8.138 (7.964–8.419) | 8.202 (8.063–8.445) |

The original game estimator took **1.73×** and **1.77×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.38×** and **1.37×**. Rust beat Rattle on **21 of 128 ordered** and **15 of 128 shuffled** passes. The Rattle median was about 7% lower than Rust on both orders.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 246.495 | 558.309 | 42.070 | 942.544 | 134.87 |
| ordered | Numeric Node | 245.869 | 554.725 | 21.081 | 918.544 | 134.83 |
| ordered | Rust | 0.952 | 25.812 | 8.671 | 70.196 | 23.23 |
| ordered | Rattle | 0.448 | 34.894 | 7.963 | 74.837 | 14.11 |
| shuffled | Game projection | 247.133 | 568.358 | 24.714 | 931.368 | 134.74 |
| shuffled | Numeric Node | 252.897 | 569.952 | 17.914 | 929.059 | 135.26 |
| shuffled | Rust | 1.020 | 26.039 | 8.831 | 69.890 | 23.19 |
| shuffled | Rattle | 0.459 | 35.206 | 8.137 | 76.040 | 14.10 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 1,400,401,225,443,675. The checksum adds each turn count and the XOR of the two 32-bit halves of each floating result. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

In the [repeat](repeat.json) the measured sources and executable hashes were unchanged. Warm medians were Rust ordered 8.795 ms, Rattle ordered 8.214 ms, Rust shuffled 8.716 ms and Rattle shuffled 8.220 ms. Rust was faster through fresh-process output on both orders in the first series. The full estimate workloads differ from the earlier single hit benchmark, where the compatibility calculation was slower than Rust.

## Engineering and limits

Both implementations passed native test groups, optimized whole-program checks with fallback disabled and all four byte comparisons. The second implementation reverses the order of zero and nonfinite checks and inverts the conditionals for selected inputs. The [fifteen proof challenges](../controls.py) include retaining the old zero sign, accepting a hit tie, using the wrong power, reapplying a progress bonus, mixing cache sources and swapping an expectation. The verifier rejected each twice. Three cases produced explicit witnesses. The diagnostic checker refused sixty damaged copies in each run.

The [build record](build.json) retains the original 23.17-second library and failed 21.32-second test command. Revised v1 tests passed after a 13.40-second library and a 17.73-second test command. The first adapter link failed an index increment bound after 13.18 seconds. The corrected link took 16.07 seconds. For v2 the library, tests and link took 21.51, 19.57 and 19.39 seconds with the existing cache. The last link peaked at 1,440,668 KiB. The library, test and adapter theorem actions took 3.41, 5.37 and 5.40 seconds, with 5.96 seconds for the verdict. Actions can overlap. Rust compilation took 0.58 seconds on the first run, with a different scope.

The original kernel, benchmark and adapter tasks took about 403, 85 and 268 seconds including waits. These exclude host investigation, specification repairs, reporting and review. The signed-zero correction required no human edit. The tests show why an agent’s own revised expectations are insufficient as the only oracle.

The proof concerns the declared numerical graph. It does not prove equivalence to all Node builds, actual randomness, object parsing or stateful encounters. See [reproduction instructions](../README.md).
