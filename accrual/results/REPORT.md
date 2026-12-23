# One millisecond behind can cost two turns

A saved time of 12:00:00.372 and an evaluation at 12:00:00.371 give −1 ms elapsed. The [pinned calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.ts#L13-L84) floors elapsed seconds to −1. The Champion rate gives −110 hundredths. Dividing by 100 and flooring gives −2, with 90 hundredths left. A clock one millisecond ahead in the other direction earns zero whole seconds.

The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts) reads the capped balance and raw progress separately. We supplied synthetic bank rows through a mock conditional writer. All examples start with zero fractional progress.

| Tier | Stored | Elapsed ms | Operation | Service read | Proposed balance | Proposed progress |
|---|---:|---:|---|---:|---:|---:|
| Free | 0 | −1 | Refund one | −1 | 0 | 0 |
| Champion | 0 | −1 | Refund one | −2 | −1 | 90 |
| Champion | 0 | 0 | Refund one | 0 | 1 | 0 |
| Free | 100 | −1 | Spend one | 99 | 98 | 0 |
| Champion | 100 | −1 | Spend one | 98 | 97 | 90 |
| Champion | 100 | 0 | Spend one | 100 | 99 | 0 |

In the second case the mock writer accepted the proposal. The receipt reported one refunded turn and 86,401,000 ms until capacity. The refund routine limits the upper end but does not add a lower clamp. With two stored Champion turns and −1 ms elapsed, paying one was already unaffordable. A bank starting at its cap takes a separate short circuit. The rules therefore depend on stored balance as well as time direction.

The [service probes](../reference.mjs) ran 192 calls over two tiers, four balances per tier, two starting fractions, six elapsed intervals and two operations. All receipts and rejection shapes were checked. There were 161 mock writes, seven of them negative. [Selected receipts](reference.json). No actual database was contacted. Clock reversal, storage acceptance and incidence in production are unknown. This study preserves the observed behavior and leaves the product decision open.

## What the proof adds

The uncapped helper starts from zero and uses the maximum safe integer as a ceiling. Within a year, at rates up to 1,000 turns per second, that ceiling cannot bind. The specified signed hundredths must equal 100 times whole credit minus 100 times whole debt plus the remainder. The [checked predicates](../specs/Lib.antt) require the remainder to be below 100 and the [implementation](../src/lib.rt) also proves the two whole parts cannot both be positive. Its multiplication bound allows 31,536,001 ticks times 4,294,967,295, or 135,446,092,910,087,295 hundredths. This is a bound on native intermediate arithmetic. The comparison with the original calculator uses the narrower finite rates in the contract.

Of 200,000 time reads, 100,303 had the backward flag. There were 87,632 negative results, 83,101 positive results and 29,267 whole zeros. Truncating the signed seconds toward zero changed the returned pair on 89,966 rows. The verifier supplied a one-millisecond example for the backward truncation mutation. It also supplied a one-millisecond forward example when that branch was changed to round up.

## Two rounding steps

The game first multiplies the rate by 100 in binary64, then rounds the product. We reconstructed the scaled value from both public getters at one second on 300,000 directed rates. For each of the 100,000 half steps from 0.005 through 999.995 we tested the nearest binary64 representation and both adjacent values.

* For `0.004999999999999999`, adding 0.5 before flooring returns one. The pinned rounding returns zero. This substitution changed one row.
* For `0.015`, the exact stored input is slightly below the decimal value. Binary64 multiplication rounds its product to 1.5. The game rounds to two. Keeping the product as an exact fraction until the final rounding returns one. That alternative changed 54,824 rows.

The [model](../model.py) uses exact integer ratios and signed Euclidean division. It matched every row. These are synthetic rate inputs close to half steps. They do not indicate a discrepancy between the default Free and Champion rate settings.

A separate 100,000-row grid accepted 46,970 amounts. The predicate requires an integer inside inclusive bounds. It accepts negative amounts if the caller permits them, whereas the spending helper requires a positive cost. The fixture also probes nonfinite arguments outside the proven finite domain. A source search found the two public function definitions and no direct calls by those names in the pinned application or package sources outside tests. The service uses shared snapshot behavior through other getters.

Both checked programs passed six test groups and the three exact replay grids. The [alternate](../controls.py) uses two saturating differences on the backward path. Eleven single mutations failed the intended proof obligations in two runs. Six included solver assignments. The rejection checker refused 44 damaged diagnostics per run.

## Compute benchmark

The game projection calls both public date-based getters to recover the whole balance and progress. Each performs its own snapshot calculation. We prepare the Date objects before timing. The three numeric workers receive elapsed milliseconds and compute both fields in one pass. The integer amount predicate and service probes are outside the measured span. The table shows median ms per 200,000 time reads with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 5.901 (5.770–6.039) | 6.859 (6.661–7.090) |
| Numeric Node | 2.618 (2.583–2.684) | 3.624 (3.581–3.690) |
| Rust | 1.203 (1.177–1.247) | 1.336 (1.311–1.390) |
| Rattle | 1.095 (1.073–1.140) | 1.117 (1.093–1.187) |

The original projection took **5.39×** and **6.14×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.39×** and **3.24×**. Rust led Rattle in **9 of 128 ordered** and **6 of 128 shuffled** paired samples. Rattle led the warm medians on both orders. The direct numeric comparison reduces the effect of dates and repeated public getter calls.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 125.114 | 154.714 | 38.359 | 395.466 | 172.33 |
| ordered | Numeric Node | 124.279 | 89.321 | 12.167 | 287.498 | 113.97 |
| ordered | Rust | 0.884 | 17.893 | 1.193 | 41.643 | 14.38 |
| ordered | Rattle | 0.427 | 23.572 | 1.128 | 42.144 | 9.46 |
| shuffled | Game projection | 123.651 | 144.320 | 36.563 | 385.810 | 172.06 |
| shuffled | Numeric Node | 124.854 | 85.411 | 6.262 | 279.400 | 113.46 |
| shuffled | Rust | 0.859 | 18.032 | 1.306 | 41.835 | 14.38 |
| shuffled | Rattle | 0.426 | 24.030 | 1.109 | 42.688 | 9.46 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 316,772,886,148,198. The checksum sums whole credit, debt magnitude and the nonnegative remainder. All 168 output files matched in full. [Raw data](timing.json) and [reader](check.py).

Rust had slightly smaller fresh total medians while Rattle had a smaller memory peak. Startup, parsing and output can change the ranking. A worker boundary for individual requests would need separate measurement.

## Development effort

The [first library, test and link commands](build.json) passed in 20.54, 19.24 and 16.17 s with the existing compiler and action cache. The library theorem and replay verdict actions took 3.275 and 5.206 s. After consolidating the two Node input parsers we verified repeat passes, truncated inputs and output bytes, then repeated the entire benchmark. We then extended the separate rate grid to all half steps in the contract and renamed the adapter’s finite amount limit for precision. Both programs passed the expanded grid, and the measured binary was byte-identical. The tables use the new source manifest and final measurement. Rust compiled in 0.537 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and cache hits differ.

The kernel, replay and benchmark authors took about 423, 229 and 76 s respectively including tool waits. Some work overlapped. Orchestration and review were outside these measurements.
