# Same tier draw, different opponents

In the pinned [direct combat service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts#L101-L138) the random tier shift happens before the service chooses its candidate set. It considers mobs at that tier even when progress has yet to unlock it. The [ambush service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts#L104-L141) filters first and can search downward.

The [pinned route fixture](routes.json) used one equally weighted mob per tier, default thresholds 0, 25, 50 and 75%, zero progress, tier one selected and a second roll of 0.5. Both callers agreed on which tier to try.

| First draw | Target | Direct zone combat | Exploration ambush |
|---:|---:|---:|---:|
| 0.80 | 2 | 2 | 1 |
| 0.95 | 3 | 3 | 1 |

In another fixture, tiers one, two and four are unlocked and only tiers one and two have mobs. A 0.15 draw moves four to the missing tier three. Direct combat finds neither the target nor the current tier and falls back to all mobs. It doubles tier two's weight from 100 to 200. The ambush searches downward, leaving just tier two at weight 100. The highest unlocked tier four has no mob, so tier two receives no promotion. The second draw of 0.1 chooses tier one in direct combat and tier two in the ambush.

The [probe](../routes.mjs) used original route code and the original engine and weighted picker. The ambush fixture reproduces the [weight-key adapter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/helpers.ts#L118-L127) in a stub and supplies an identity function for the disabled tracking policy. All weights were finite, so the adapter’s missing-weight fallback was never used. Tutorial, explicit targeting, event and family adjustments were absent. The prefix selector was stubbed to return null without a draw. Selection stops at template conversion, before combat or rewards. Each trial shown above took one draw for tier displacement and one for weighted selection. An ambush with only a locked mob returned without calling either. This experiment documents the difference without deciding which gameplay is preferable.

## How zero weight wins

The pinned [picker](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/pickWeighted.ts) clips negatives at zero. It returns no item when the total is zero. Otherwise it subtracts each weight from the scaled roll and accepts a remainder **at most zero**. If the scan finishes without a match, it returns the final item.

* With weights `[0, 100]` and a zero draw the initial remainder is exactly zero. The first subtraction leaves zero and the first item wins. Both route probes did this.
* [Row 49,468](model.json) has weights `[0.1, 0.1, 0.1, 0.3, 0]` and draw `0.9999999999999999`. The ordered total is 0.6000000000000001. After multiplication and all five subtractions the remaining value is 2⁻⁵⁴. No entry passed the comparison. The final fallback selects the zero at position five.

Among 100,000 designed picks, 7,664 took no draw. On 1,207 picks the selected entry had nonpositive raw weight. Of these, 1,160 used draw zero, six had a product that underflowed to zero, and 41 reached the final entry with a positive remainder. The [Python model](../model.py) checked the shortest such fallback example with exact fractions rounded after each operation. Changing the comparison to strict less-than changed 12,549 positions. The grid oversamples ties, tiny weights and maximum draws. These results say nothing about their live frequency.

## Proof and replay

Two checked O3 programs matched all three [grids](../grids.sha256). The tier grid has 1,176 displacements, including each boundary and both nearest neighbors. A separate 50,000-pool sweep includes empty tables, gaps, out-of-order thresholds and a 4,096-mob case. The ordered picker grid includes an independent list of length 4,096.

In the pool sweep, the [fixture](../reference.mjs) reconstructs both policies around the original filtering, displacement and picker functions. It compares the positions and weights of all 100,201 retained entries, both candidate counts, both totals, choices and draw use. The separate route examples are linked to the first five cases. Across the sweep, 23,868 original positions differed including no-choice results. Of 25,504 rows where both chose a mob, 7,063 chose different positions. The direct policy picked a tier absent from the unlocked set 21,444 times, including synthetic configurations that omit tiers entirely. A nonempty filtered list lacked the highest unlocked tier on 8,920 rows.

The [slice invariants](../proofs/Invariants.antt) preserve the answer while consuming each item, including the ordered float accumulator and the one-based selection bound. They check the full weighted scan on any finite slice. The caller's tier map, ordered assembly of candidates and connection between policies are replayed. The ledger keeps filtering partial for that reason.

The [alternate](../controls.py) reverses the peak guard, tests distinct tiers with a conjunction and reverses the operands of the picker comparison. Both variants passed seven groups and all replay comparisons. Thirteen individual changes failed the intended goals twice. A strict picker comparison broke preservation of the first-hit loop invariant. The solver gave concrete assignments for two other changes, including a candidate tier of one at an inclusive limit of one. The classifier refused 52 deliberately altered diagnostics per run.

## Compute benchmark

The game worker calls the pinned generic picker on object arrays. A scoped callback supplies the next draw and records its use. The numeric workers use flat binary64 buffers. All workers compute the total, make the selection and store the one-based index and draw count. Filtering, displacement and route processing are excluded. The table shows median ms per 100,000 prepared lists with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 9.004 (8.839–9.284) | 8.866 (8.652–9.187) |
| Numeric Node | 5.611 (5.461–5.878) | 5.717 (5.535–5.942) |
| Rust | 2.384 (2.345–2.471) | 2.364 (2.335–2.432) |
| Rattle | 3.365 (3.295–3.571) | 3.355 (3.297–3.485) |

The original picker took **2.68×** and **2.64×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.67×** and **1.70×**. Rust beat Rattle in **128 of 128 ordered** and **128 of 128 shuffled** comparisons. The compiled programs led both Node variants on the median. The warm result favors Rust for this slice traversal.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 127.548 | 885.628 | 26.809 | 1070.965 | 217.45 |
| ordered | Numeric Node | 125.794 | 762.885 | 8.807 | 925.281 | 113.19 |
| ordered | Rust | 0.840 | 32.639 | 2.350 | 43.786 | 26.79 |
| ordered | Rattle | 0.431 | 31.988 | 3.366 | 41.466 | 10.44 |
| shuffled | Game projection | 124.197 | 889.311 | 23.798 | 1069.363 | 217.40 |
| shuffled | Numeric Node | 126.820 | 757.356 | 8.255 | 918.060 | 113.24 |
| shuffled | Rust | 0.864 | 32.364 | 2.370 | 43.334 | 26.76 |
| shuffled | Rattle | 0.432 | 31.971 | 3.414 | 41.829 | 10.43 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 540,403. The checksum adds the selected indices and draw counts. All 168 output files matched. [Raw data](timing.json) and [reader](check.py).

The game benchmark builds object lists during parsing. The first trial also built unused numeric lists in game mode. We removed that duplicate work, retested both parsers and ran the full benchmark again. The tables use the corrected run. Rattle used less peak worker memory and had a small lead in fresh total time. The warm picker result and the fresh-process ordering differ. The adapter scans the unlocked tiers separately for each mob, outside the benchmark. A production assessment would need to include candidate construction and reuse.

## Development cost

The first [library check](build.json) ran 18.82 s without the loop invariant file because the staging helper omitted it. The helper was corrected. The next 21.38 s run found unchecked arithmetic in the test code that derived neighboring bit patterns. Explicit bit literals and equality checks fixed those obligations. The next library and test runs took 15.92 and 20.45 s. A test had encoded the 0.90 cutoff two steps too low. The pinned engine gives exactly the binary64 literal 0.9 after adding 0.15 to 0.75. We corrected the expected bits and checked the surrounding values. Neither the frozen specification nor the cutoff implementation changed.

The final library and test runs took 12.19 and 17.45 s with the existing action cache. The initial O3 link took 17.97 s. After removing a duplicated tier field from the replay workspace, the final link took 18.01 s. The final library theorem and replay verdict actions took 3.445 and 5.353 s. Rust compiled in 0.552 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The compiler tasks have different scopes.

The initial kernel author took about 439 s before reporting the missing staging file. The replay, benchmark and route fixture authors took about 399, 71 and 152 s. Durations include waits and can overlap. Host repairs, orchestration and review time are excluded.
