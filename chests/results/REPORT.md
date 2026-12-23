# A winning recipe roll can still give an item

The [pinned service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chestService.ts#L458-L515) skips the advanced-item test only if a recipe was actually unlocked. If every recipe is known, a successful recipe test still reaches the advanced-item test. A replay must distinguish a test from its effect.

The first three [recorded requests](reference.json) use two recipes and the same draws. Each request carries forward the known prefix. The selection draw is zero, so each unlock takes the first unknown recipe. When both are known the service selects an item from the full set.

| Request | Known before | Recipe test | Actual special result | Trace |
|---|---:|---|---|---:|
| 1 | 0 | Pass | Unlock recipe 1 | 123 |
| 2 | 1 | Pass | Unlock recipe 2 | 123 |
| 3 | 2 | Pass | Request item from recipe 1 | 1245 |

Digits 1 and 2 are the material and recipe tests. Digit 3 chooses an unknown recipe, 4 tests for an advanced grant and 5 chooses its recipe. The [recording client](../service.mjs) replaces the lower-level drop writer, which consumes no draws in this fixture. These traces exclude random calls that would normally occur inside that writer. The handler’s own recipe and item selections use its pinned random integer helper.

## What the material count means

In the first request the chest has four rooms, two auto-resolved bonus rooms, an elite and a mini-boss. The initial material count is six. The auto-resolve factor is 1.25, giving eight base attempts after rounding up. The role bonus adds 0.7 to that factor, giving twelve reported material rolls. The current pool contains no eligible role resource. The service requests eight base attempts and zero role attempts. It separately requests four signature attempts using a higher-rarity fallback.

In the 120,000-row fixture, 55,007 reported counts exceeded the sum of base and actual role attempts. Signature attempts use a separate calculation. In 30,015 rows the fixture supplied a fallback signature after a zone lookup. No item quantity follows directly from these call counts. The experiment records the service’s requests before resolving actual loot.

### A rounding boundary

For a synthetic three-room case with one auto-resolved bonus room, no elites and two mini-bosses, six initial rolls give 13 attempts using exact fractions. Binary64 arithmetic produces a number slightly above 13, and rounding up gives 14. This is row 40,158. Exact fractions changed 224 reported counts. The test deliberately allows combinations beyond those produced by normal encounter generation. In particular the pinned room promotion path places at most one mini-boss.

## Verification and comparison

Both programs passed six native groups, their checked whole-program O3 verdicts and all output comparisons. All 100,000 engine table rows and 120,000 reward rows agreed with the [integer rounding model](model.json). The [contract](../CONTRACT.md) bounds the helper inputs and distinguishes the service projection from loot and persistence.

* Of 100,000 table lookups, 2,970 target boundaries. Room counts of four or more select epic. Legendary is present in the constants and switch branches but is unreachable through this room classifier. A callback returning exactly one can produce one more than the stated maximum in both the legacy and current functions. In the paired lookup grid, each helper exceeded its range on 180 rows with intentionally injected values at or above one. Normal `Math.random()` excludes one.
* Of 120,000 reward requests, 39,966 are directed and the rest are deterministic mixed inputs. There were 9,544 recipe unlocks, 18,507 advanced requests and 91,949 cases with neither. Of the 6,119 successful recipe tests with a nonempty but fully known list, 1,885 went on to request an advanced item. Another 2,999 successful tests had no candidates at all.
* The service does not return the intermediate probabilities. The reference emits them from the pinned engine tables and service formula. The observed writes, calls, traces and draws at and around the cutoffs test the resulting behavior separately. Counts describe the designed inputs and cannot estimate live frequencies.

[Eleven faults](../controls.py) each failed the expected return clause twice. The solver printed concrete assignments for lowering the maximum rank, dropping one signature attempt per mini-boss, ignoring role eligibility and treating an all-known list as unlockable. The model supplies separate examples for every fault, also covering an excluded upper material count, non-strict probabilities, full instead of fractional auto bonus, flooring attempts, forgetting the known prefix and taking an extra draw. The equivalent variant uses a branch-based room classifier and guarded subtraction for extra attempts.

## Compute benchmark

The game worker uses the pinned room-based functions and a numeric projection of the service. It builds an intermediate array and makes a callback for the recorded material draw. Numeric Node, Rust and Rattle use direct computation with preallocated output. The timed path excludes the async service, table resolution, material grants and storage. The table shows median ms per 120,000 projected reward calls with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game calculators | 10.789 (10.558–11.128) | 12.352 (12.052–12.671) |
| Numeric Node | 3.076 (3.010–3.293) | 3.702 (3.656–3.872) |
| Rust | 1.339 (1.304–1.377) | 1.833 (1.800–1.884) |
| Rattle | 1.471 (1.436–1.540) | 1.786 (1.750–1.830) |

The game calculators took **7.33×** and **6.92×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.09×** and **2.07×**. Rust had the lower ordered median, while Rattle had the lower shuffled median. Rust won **119 of 128 ordered** and **27 of 128 shuffled** paired passes.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game calculators | 118.512 | 144.729 | 29.199 | 410.662 | 140.54 |
| ordered | Numeric Node | 119.542 | 144.127 | 19.098 | 397.162 | 138.11 |
| ordered | Rust | 0.879 | 33.765 | 1.332 | 84.395 | 20.40 |
| ordered | Rattle | 0.450 | 27.440 | 1.419 | 66.219 | 15.92 |
| shuffled | Game calculators | 116.374 | 145.444 | 30.843 | 411.228 | 144.36 |
| shuffled | Numeric Node | 118.207 | 141.197 | 10.041 | 388.437 | 142.33 |
| shuffled | Rust | 0.897 | 33.866 | 1.825 | 83.913 | 20.39 |
| shuffled | Rattle | 0.440 | 27.756 | 1.739 | 66.696 | 15.91 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 675,010,736,535,138. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

### Independent process repeat

The initial shuffled median difference was small, so we repeated the entire series. The [second run](repeat.json) used the same input and answer hashes, executable identities, source files and CPU. These are separate medians in ms per 120,000 calls. The last column counts faster Rust passes out of 128 paired warm measurements.

| Order | Game calculators | Numeric Node | Rust | Rattle | Rust wins |
|---|---:|---:|---:|---:|---:|
| ordered | 10.744 | 3.019 | 1.324 | 1.442 | 108 |
| shuffled | 12.370 | 3.735 | 1.835 | 1.769 | 29 |

The direction repeated for both orders. Each run separately passed 1,896 checksums and 168 output checks. This does not establish a consistent native winner across workloads.

### Engineering cost

The [build record](build.json) uses an existing compiler and action cache. The first build failed after 18.60 s on missing size and bit-neighbor bounds in a test helper. Specifying that helper’s valid inputs let the unchanged kernel pass. The library and six test groups then took 14.81 and 19.76 s. Simplification used capped subtraction and combined eligibility checks. The final library, tests and link took 16.16, 17.94 and 18.29 s. Bazel attributed 3.475 s to the library theorem and 5.424 s to the verdict. The first Rust build took 0.720 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The caches and build scopes differ.

The kernel author took 483 s including checks and the benchmark worker took 79 s. No separate human decision was needed. This excludes orchestration, total token use, review and any production integration work.
