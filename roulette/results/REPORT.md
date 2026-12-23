# The stored value and the selected number can differ

The pinned game writes a player's supplied text into a virtual wager. Validation and winning membership interpret the text again. A synthetic straight for `12.9` with ten gold was accepted, stored as `12.9`, and credited 360 when the recorded result was 12.

| Type | Stored or supplied text | Pinned behavior |
|---|---|---|
| Straight | `12.9` | Decimal prefix 12 |
| Straight | `1e2` | Decimal prefix 1 |
| Straight | `0x10` | Decimal prefix 0 |
| Split | `,1` | Empty token converts to zero, so the pair is 0 and 1 |
| Split | `3,4` | Rejected at the row boundary |
| Corner | `1,02,4.0,5` | Accepted as the same four numbers as `5,4,2,1` |
| Column | `col01` | Rejected because the label is not an exact match |

The [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts) calls decimal `parseInt` for straights and `Number` on comma-separated elements. The [first two stored examples](routes.json) in the mixed round were `12.9` and `,1`. Other examples above are [engine calls](reference.json). The [HTTP route schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L48-L62) requires a string for this field. The fixtures call the service directly, bypassing HTTP, season and location checks.

## Sequential accounting

In a separate run of the [pinned service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts), 19 accepted placements went through a mocked transaction client. At 49,999 ms the service accepted the final placement. At 50,000 ms it rejected a new one. At 59,999 ms the phase was spinning and no draw had been made. A recorded draw of 0.33 at 60,000 ms returned slot 12. The three positive awards to the first account were aggregated into one credit.

| Synthetic account | Gold before settlement | Credit | Gold after |
|---|---:|---:|---:|
| p1 | 9,940 | 430 | 10,370 |
| p2 | 450 | 90 | 540 |
| p3 | 960 | 0 | 960 |
| p4 | 38 | 0 | 38 |
| p5 | 50 | 0 | 50 |

We repeated the entire fixture with a late submission as the first call at 60,000 ms. It triggered settlement before rejecting the new placement. The two runs produced identical result records and balances. Both displayed the stored result again at 60,500 ms without another spin or credit. These are sequential call observations with in-memory objects. The local stand-ins do not implement transaction rollback, key expiry or competing callers.

The decision grid covers 19,200 combinations of prior validation, elapsed time, balance and count. Of these, 14,400 cases through the 50-second boundary were also run through actual service placement with independently reset synthetic balances and counts. Exactly 768 were accepted. The remaining 4,800 cases at 60 seconds check just the numerical admission rule. The separate late-submission example covers settlement at that boundary. The service accepts a twelfth wager, then rejects a thirteenth. If a thirteenth also exceeds the balance, insufficient gold takes precedence. The formal rule preserves the supplied balance on rejected **placement**. A credit from settling the earlier round is separate.

## Numerical checks

The layout has 37 straight positions, 60 adjacent pairs, four color or parity selections, three dozens, three columns and 22 corners. For each of the 129 positions the fixture tested all 37 results and every ordering of a valid split or corner. The 25,715 permutation rows include 24 orderings per corner. Additional malformed values, amounts, all ordered pairs through sentinel 37 and mixed cases bring the grid to 120,000. Of these, 76,673 were accepted and 21,941 matched the supplied slot. All accepted results were compared with an [independent set model](../model.py). The checked payout bound is 36,000 virtual gold.

On the separate 100,000-draw grid, replacing binary64 multiplication by exact rational multiplication changed 14 results. On row 44 the supplied value `0.24324324324324323` times 37 rounds to nine. Multiplying that exact binary64 fraction by 37 without rounding first gives a value just below nine, which floors to eight. This is a directed numerical example. It does not establish the rate of such results under any random generator.

Both checked programs matched all three numeric grids. The [alternate](../controls.py) uses a positive range test, a reversed guard and a saturating debit under the unchanged sufficient-balance condition. Both passed eight groups. Fourteen single edits failed the expected proof obligations twice. Five edits produced concrete solver assignments. The diagnostic checker refused 56 damaged logs per run. The checked code does not parse arbitrary JavaScript strings, and the service wrapper supplies the original type and amount classifications.

## Compute benchmark

Each worker returns the validation reason, slot color, win flag and gross payout. The game receives prepared string arguments. It parses them, checks the layout, constructs number sets on valid inputs and maps errors to codes. Numeric Node, Rust and Rattle receive decoded fields and validate shape, order and membership directly. Inputs include invalid cases. The table shows median ms per 120,000 virtual wagers with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 83.568 (82.468–84.885) | 90.223 (89.157–92.344) |
| Numeric Node | 2.575 (2.539–2.691) | 3.139 (3.100–3.300) |
| Rust | 1.384 (1.366–1.431) | 1.695 (1.676–1.746) |
| Rattle | 1.655 (1.620–1.691) | 1.825 (1.800–1.913) |

The original projection took **50.50×** and **49.43×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.56×** and **1.72×**. Rust was faster than Rattle in **127 of 128 ordered** and **112 of 128 shuffled** comparisons. Both compiled versions beat numeric Node on the median. The full game call has significantly different work from all three numeric projections.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 123.045 | 119.924 | 120.814 | 395.624 | 129.78 |
| ordered | Numeric Node | 122.565 | 29.149 | 12.614 | 214.798 | 106.07 |
| ordered | Rust | 0.772 | 11.824 | 1.380 | 27.667 | 9.55 |
| ordered | Rattle | 0.371 | 16.454 | 1.671 | 28.085 | 6.26 |
| shuffled | Game projection | 120.841 | 119.565 | 123.964 | 399.185 | 129.89 |
| shuffled | Numeric Node | 119.665 | 29.281 | 13.204 | 214.497 | 105.36 |
| shuffled | Rust | 0.778 | 11.843 | 1.735 | 27.862 | 9.56 |
| shuffled | Rattle | 0.372 | 16.829 | 1.818 | 28.673 | 6.26 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 50,122,215. The checksum adds the four integer outputs. All 168 output files matched in full. [Raw data](timing.json) and [reader](check.py).

Rust also led the median fresh totals. Rattle used less peak worker memory. The game path includes JavaScript conversions and set creation. These measurements give no estimate of the cost of network, storage or round synchronization.

## Development cost

The [initial library check](build.json) took 93.71 s and rejected insufficient bounds in the boundary and layout test helpers. Corrected tests passed with library and test commands of 13.91 and 20.95 s. Simplification used native minimum and maximum for the four-position sorting network, combined the minimum-amount guard and eliminated duplicate game-mode benchmark buffers. Final library, tests and O3 link took 16.83, 18.21 and 16.10 s. The final library theorem and replay verdict actions took 4.100 and 5.261 s.

The Rust worker compiled in 0.630 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The comparison has different build scopes and caches. Initial kernel, replay, benchmark and mock service authors took approximately 444, 252, 108 and 122 s including waits. These durations overlap and exclude orchestration and review.
