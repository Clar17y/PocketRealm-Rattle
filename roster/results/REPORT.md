# An empty tier can still change a travel encounter

**The same draw of 0.4 picks the tier-two mob just below 50% progress and the tier-one mob at 50%.** Nothing was added or removed. The highest unlocked tier changed, so one mob lost a weight bonus.

## Two mobs with equal initial weights

The [default table](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/utils/tierUtils.ts) unlocks tiers at 0, 25, 50 and 75 percent. Give the first mob tier one, the second tier two, and each a weight of one. Leave the next tier empty. The [game filter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/mobTierFilter.ts#L9-L34) doubles the newest configured tier's weight when more than one tier remains.

| Progress | Highest unlocked | Kept weights | Picks of first mob | Picks of second mob |
|---|---:|---|---:|---:|
| 49.99999999999999% | 2 | 1 and 2 | 21,845 | 43,691 |
| 50% | 3 | 1 and 1 | 32,768 | 32,768 |

The [paired probe](../reference.mjs) used every midpoint (2i + 1) / 131,072 for i from 0 to 65,535 at both progress values. In the first row a draw in the first third selects the first mob. In the second row the cutoff moves to one half. The [integer check](../model.py) reproduced all 10,923 switches. This is a controlled two-mob example.

The [travel caller](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts#L341-L376) samples the full filtered list. The separate [direct and exploration paths](../../spawns/results/REPORT.md) use different displacement and fallback rules. Here we call the original filter and picker and reproduce the travel fallback in an offline [wrapper](../game.mjs). No live trip was started.

## What happens without a pick?

Among 50,000 generated pools there were 300,425 input positions and 100,201 retained positions. The [recorded cases](reference.json) use all the earlier pool configurations and mob weights. We compared the original ordered positions and every adjusted weight bit, then used the first recorded draw as the travel selection draw.

- 19,527 pools retained no mobs. Travel has no target and uses no draw.
- 2,182 pools retained mobs with no positive total. The picker returned no result without consuming a draw. Travel used the first retained mob. In 1,363 of those cases that mob was beyond original position one.
- 8,920 nonempty pools had no mob at the highest unlocked tier. Moving the bonus down to the highest *present* tier would change weights in 3,738 pools.

The [supplemental grid](model.json) contains 131,118 rows including the paired experiment, repeated IDs, signed zeros, subnormal weights, extreme configurations and a 4,096-member list. One retained list starts with negative zero followed by a positive weight. A zero draw chooses that first position because the picker stops when the remainder is at most zero. This consumes a draw and differs from the zero-total fallback. Fifteen retained negative-zero encodings matched bit for bit.

A different edge case can select a trailing zero weight. With retained weights 0.1, 0.1, 0.1, 0.3 and 0, two adjacent valid draws give different results. At the third representable value below one, the fourth subtraction crosses zero. One step higher, a positive remainder survives all five subtractions and the picker falls through to the last position. The [native test](../src/tests.rt) includes a filtered-out row before both positions in the original list.

## Proving that a scan can be skipped

The [baseline](../src/lib.rt) finds the highest unlocked configured tier, tests for a different eligible tier, then fills the two buffers in stable order. The [formal result](../specs/Lib.antt) constrains the unused suffixes as well as the returned prefix. The picker receives exactly that prefix. The final travel position refers to the original input, even when several earlier rows were filtered out.

In 9,362 pools **no configured tier was unlocked**. They included 55,577 mob positions. An [alternative](../shortcut.py) returns after finding a maximum of zero. Three [lemmas](../Shortcut.antt) establish that every lookup then gives zero, filling keeps both output buffers unchanged and the full filter returns count zero. The optimization uses a three-line guard. Its supporting proof was longer than the change.

The game replay checks that the returned objects are copies with matching identities, original tier and shared nested payload. That object behavior, resolving null defaults and joining a position back to an object remain empirical. The theorem covers numerical values within the [stated domain](../CONTRACT.md).

## Compute benchmark

The game mode uses prebuilt objects, derives the maximum for reporting, calls the actual filter and picker, then projects the original indices and adjusted weights. The filter itself also resolves the maximum. The other three implementations use numeric arrays and compute the maximum once. Numeric Node and Rust collect the unlocked keys in one pass and already skip the mob scan if there are none. Both check for a second tier while filtering. Baseline Rattle searches the configured list per mob in separate passes for the second tier and the retained rows. All workers start with the same tier table, progress, raw mobs and one recorded draw. They produce all retained positions and weight bits, totals, counts, draw use and both selection positions. The table shows median ms per 50,000 pools with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 84.768 (81.730–88.463) | 87.771 (84.639–89.747) |
| Numeric Node | 6.057 (5.743–6.439) | 6.069 (5.815–6.317) |
| Rust | 3.330 (3.221–3.502) | 3.339 (3.259–3.563) |
| Rattle | 6.975 (6.737–7.310) | 7.103 (6.863–7.421) |

The game projection took **12.15×** and **12.36×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **0.87×** and **0.85×**. Rust led Rattle in **128 of 128 ordered** and **128 of 128 shuffled** pairs. Numeric Node had the lower median in both orders. This panel uses the original complete Rattle implementation.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 139.208 | 744.311 | 224.509 | 1170.039 | 200.39 |
| ordered | Numeric Node | 139.932 | 616.048 | 22.357 | 844.980 | 120.30 |
| ordered | Rust | 0.971 | 30.442 | 3.230 | 54.105 | 22.64 |
| ordered | Rattle | 0.471 | 42.208 | 7.312 | 68.065 | 18.42 |
| shuffled | Game projection | 138.725 | 740.904 | 216.335 | 1165.704 | 199.46 |
| shuffled | Numeric Node | 138.223 | 629.834 | 14.117 | 844.460 | 119.93 |
| shuffled | Rust | 1.016 | 30.942 | 3.233 | 54.275 | 22.69 |
| shuffled | Rattle | 0.478 | 39.358 | 7.294 | 64.299 | 18.35 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Ordered inputs ran first. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 178,056,738,767,569. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

## Does the shortcut close the gap?

The [matched comparison](contrast.json) replaces the original game with the checked shortcut. The three other workers and all inputs remain identical. Because the shortcut and numeric Node were close, we [repeated](repeat.json) this comparison. Values are median milliseconds. Savings compare the shortcut with the original Rattle worker in the same panel. The ranges use the eight group medians per order.

| Run | Order | Numeric Node | Rust | Rattle | Shortcut | Time saved | Group range | Shortcut beat Node |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| First | ordered | 5.880 | 3.304 | 7.030 | 5.910 | 15.9% | 11.9–19.3% | 65/128 |
| First | shuffled | 5.911 | 3.338 | 7.056 | 5.988 | 15.1% | 11.3–17.6% | 56/128 |
| Repeat | ordered | 5.790 | 3.280 | 6.979 | 5.820 | 16.6% | 13.3–20.3% | 60/128 |
| Repeat | shuffled | 5.872 | 3.320 | 6.975 | 5.995 | 14.0% | 10.6–17.2% | 66/128 |

The shortcut saved **14.0–16.6%** and beat the original version on 493 of 512 passes. The numeric Node median remained slightly lower in all four comparisons. The shortcut beat it on 247 passes. Rust remained faster. The shortcut can run on 18.7% of these generated pools. **It never runs on the default table at nonnegative progress**, since tier one unlocks at zero. No speedup is established for a default-table zone. The published baseline remains available for reproducing this comparison. Each added panel matched 1,896 checksums and 168 full output files.

## Effort and controls

All three versions passed five native groups and both replay files. The second version uses a different maximum test, a saturating index for fallback and another way to slice the picker inputs. The third adds the early return. Each whole-program O3 verdict matched its executable with optimization fallback disabled. The 16 [deliberate errors](../controls.py) in the baseline failed their expected obligations twice. The solver did not print concrete witnesses. The diagnostic checker refused 64 altered copies per run. A [separate check](../wire.py) covered signed zero and 16 malformed or out-of-range requests.

The [first build](build.json) stopped after 36.25 seconds on four test arithmetic obligations for adjacent floating-point bit patterns. Explicit encodings with equality checks let the unchanged library and revised tests pass in 19.49 and 27.14 seconds. The first link failed after 11.39 seconds on a reference field in a postcondition. Correcting it yielded a 17.52-second link at 1,403,024 KiB peak. The library and test theorem actions took 4.23 and 10.99 seconds, the adapter theorem 5.04 and its verdict 5.52 seconds. Actions can overlap and reuse cached dependencies. Rust compiled in 0.71 seconds in the primary comparison with different checks.

The library, replay, benchmark and shortcut authors took about 391, 388, 109 and 312 seconds respectively including waits. Tasks can overlap. The durations exclude reference generation, orchestration, measurement and review. No human code repair was needed. [Reproduction](../README.md).
