# The same mob draws can give a different total HP

**Moving the elite room changed the total starting HP for 31,456 of 32,768 member tapes in Spider Nest.** Yet over the full set, every elite position produced the same distribution of HP. The first observation matters when replaying a particular expedition. The second means these results give no reason to prefer an elite position for a lower HP total.

## Where the extra 120 HP comes from

The [generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/expedition/roomGenerator.ts) shuffles the non-boss rooms **before** making the individual enemy choices. A tier-one expedition has three ordinary rooms with four mobs each, one elite room with three mobs and a fixed final boss.

![The same rolls applied to the elite room first and fourth give 3,940 and 4,060 HP respectively.](order.svg)

In this [recorded example](reference.json), the first three member rolls are 0.75 and the next twelve are 0.25. The first three select the second entry in the available roster. With the elite room first, all three elite mobs have 280 HP each. With the elite room fourth they have 350 HP each. The three ordinary mobs now receiving those higher rolls have 120 HP instead of 150. The total changes by 3 × (70 − 30) = 120. The fixed boss always contributes 1,300 HP.

## Holding the member choices fixed

For each theme, the [fixture](../game.mjs) tried every pattern of the 15 binary member choices with the elite room in each of the four possible positions. Only the first shuffle draw changes between the four runs. The next two swaps leave the rooms in place. That gives 131,072 comparisons across four themes and **524,288 generated layouts**. This exhaustive comparison covers the tier-one composition and the two roster choices at each random slot.

| Theme | Tapes whose total changed | Largest change | All HP totals, min–max | Mean at each position |
|---|---:|---:|---:|---:|
| Spider Nest | 31,456 | 120 | 3,580–4,150 | 3,865 |
| Wolf Pack | 31,456 | 150 | 3,860–4,460 | 4,160 |
| Bandit Camp | 0 | 0 | 3,700–4,300 | 4,000 |
| Corrupted Grove | 31,456 | 180 | 3,500–4,280 | 3,890 |

Bandit Camp has the same 40 HP difference between its two ordinary entries as between its two elite entries. For a fixed pattern, the number of second choices determines the total regardless of which room gets them. The other themes have different gaps.

The [model](../model.py) counts the high bits in the three elite positions and in the remaining twelve positions. It independently reproduces every total and compares complete frequency tables across all four positions. Moving the elite positions simply permutes which three of the fifteen bits apply to elite mobs. Enumerating every pattern gives the same histogram after that permutation. [Recorded frequencies](model.json).

Initial HP alone does not measure difficulty. Enemy order, combat actions and resources carried between rooms can all affect a run. The [earlier launch probe](../../expedition/results/REPORT.md) found that only displayed tier one has themes in this revision. The higher compositions below are direct generator calls with those rosters.

## From a sequence of draws to room records

The [formal result](../specs/Lib.antt) includes the room count, final draw cursor and all eight output records. Each contains its type, member count, event flag and five slots of roster code, initial HP and template identifier. Unused slots in active rooms have a defined padding code. Unused whole rooms keep their previous contents. The caller still translates strings, phase templates and stats into roster entries and maps them back to JavaScript objects.

The theorem bounds consumption by 46 and checks the exact value relative to the model. A separate finite check establishes the sharper capacities. The [independent program](../model.py) enumerated every tuple of legal Fisher–Yates swap indices, compared a forward swap array with the inverse position calculation and counted the choices for each resulting room. A mini-boss in slot zero and the fixed final boss use no draw.

| Generator index | Labeled shuffle paths | Shuffle draws | Member draws | Total |
|---:|---:|---:|---:|---:|
| 0 | 24 | 3 | 15 | 18 |
| 1 | 120 | 4 | 22 | 26 |
| 2 | 5,040 | 6 | 30 | 36 |

All 5,184 paths consumed exactly the stated prefix. The model includes a zero beyond the end of a tape to make its indexing total. No valid path needs that value. Short tapes and unknown indices have a distinct offline failure response. The pinned game throws on an unknown composition and draws through a callback.

Both implementations reproduced 24,000 original projections, 21,357 complete buffer cases and all 131,072 sets of four HP totals. The complete grid includes each labeled path on all four themes, 329 rejected requests with untouched records and 280 requests with surplus input. The game also ran on the exact prefix for each surplus case. The [earlier step worker](../../expedition/replay/src/main.rt) reproduced all original projections.

## What the extra work costs

The [earlier benchmark](../../expedition/results/REPORT.md) retains room kinds, member counts, event flags, roster codes and draw counts. The game creates the original objects. Rust and numeric Node shuffle forward. The previous Rattle worker reconstructs each position and builds the compact answer in the adapter. The new worker generates the full room records with the selected theme's HP and zero template handles, then copies the requested fields into the same compact projection. Only the shared projection is consumed by the checksum. The separate full-record and ordering experiments are outside the timed loop.

Each row shows median milliseconds per 24,000 original layouts. Parentheses contain the middle 50% of warm passes. The [game panel](timing.json) ran first. The [numeric panel](numeric.json) replaced the game with a numeric Node control while keeping the same three compiled workers.

| Panel | Worker | Ordered | Shuffled |
|---|---|---:|---:|
| Game | Game projection | 76.712 (74.603–79.528) | 79.377 (77.059–84.243) |
| Game | Rust | 2.019 (1.939–2.174) | 2.492 (2.388–2.636) |
| Game | Rattle step | 2.736 (2.575–2.961) | 2.914 (2.734–3.172) |
| Game | Rattle layout | 3.913 (3.714–4.230) | 4.246 (4.031–4.549) |
| Numeric | Numeric Node | 2.782 (2.635–3.038) | 3.184 (3.036–3.447) |
| Numeric | Rust | 2.048 (1.942–2.243) | 2.502 (2.401–2.701) |
| Numeric | Rattle step | 2.707 (2.556–3.011) | 2.932 (2.749–3.220) |
| Numeric | Rattle layout | 3.835 (3.664–4.187) | 4.229 (4.004–4.652) |

The Node ratio compares the Node worker in that panel with the full Rattle worker. A positive percentage means the full worker took longer than the previous step-based Rattle worker. The last column counts paired passes won by the full version.

| Panel | Order | Node / full | Full time vs step | Full faster than step |
|---|---|---:|---:|---:|
| Game | ordered | 19.60× | +43.0% | 1/128 |
| Game | shuffled | 18.69× | +45.7% | 3/128 |
| Numeric | ordered | 0.73× | +41.7% | 4/128 |
| Numeric | shuffled | 0.75× | +44.2% | 1/128 |

The new version took **41.7–45.7% longer** than the earlier Rattle worker. It beat that worker on nine of 512 passes. Numeric Node and Rust also had lower medians than the new implementation in both input orders. The two Rattle versions do different work and use different record layouts. These numbers cannot isolate the overhead of verification itself.

### Fresh processes

Median milliseconds except for peak memory. The filesystem cache was warm. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the individual worker's Linux VmHWM after output and before exit. Git child processes are excluded. Only the game mode loads the pinned game modules. The native workers were already compiled.

| Panel | Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---|---:|---:|---:|---:|---:|
| Game | ordered | Game projection | 140.355 | 201.921 | 117.586 | 513.690 | 144.83 |
| Game | ordered | Rust | 0.977 | 35.113 | 2.047 | 79.158 | 24.74 |
| Game | ordered | Rattle step | 0.470 | 29.771 | 2.624 | 52.768 | 14.88 |
| Game | ordered | Rattle layout | 0.468 | 35.256 | 3.848 | 60.945 | 14.90 |
| Game | shuffled | Game projection | 140.258 | 200.632 | 112.004 | 504.731 | 144.76 |
| Game | shuffled | Rust | 0.982 | 35.595 | 2.452 | 79.617 | 24.74 |
| Game | shuffled | Rattle step | 0.480 | 28.252 | 2.845 | 53.095 | 14.88 |
| Game | shuffled | Rattle layout | 0.463 | 34.978 | 4.260 | 61.233 | 14.90 |
| Numeric | ordered | Numeric Node | 29.480 | 187.478 | 22.971 | 314.342 | 86.96 |
| Numeric | ordered | Rust | 1.055 | 36.203 | 2.075 | 80.261 | 24.74 |
| Numeric | ordered | Rattle step | 0.490 | 30.171 | 2.730 | 54.098 | 14.88 |
| Numeric | ordered | Rattle layout | 0.462 | 35.919 | 4.096 | 62.899 | 14.90 |
| Numeric | shuffled | Numeric Node | 31.048 | 184.349 | 21.598 | 301.571 | 86.91 |
| Numeric | shuffled | Rust | 1.034 | 35.037 | 2.451 | 79.668 | 24.76 |
| Numeric | shuffled | Rattle step | 0.491 | 30.321 | 2.962 | 54.784 | 14.88 |
| Numeric | shuffled | Rattle layout | 0.464 | 36.037 | 4.286 | 62.673 | 14.89 |

The larger input compositions were generated more often because the fixture covers all shuffle choices. Process results depend on parsing, output representation and initialization. They do not estimate service latency.

### How to read the panels

The [driver](../../measure/phase_benchmark.py) used [balanced rotations](../../measure/matched.py) on Linux CPU 15, Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Each panel ran in original order and then shuffled with seed 20261222, moving whole input and answer pairs together. At each order, eight process groups ran twelve discarded and sixteen retained passes each. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Passes within a process are correlated. Each panel separately matched all 1,896 checksums of 3,328,573 and 168 output files. The [reader](check.py) checks the tables and common source and executable hashes.

## Verification work

Both complete variants passed four native groups, checked O3 verdicts with optimization fallback disabled and byte-for-byte comparison on all three files. The [alternative](../controls.py) changes the tier check and the way shuffle and member offsets are computed. All 16 deliberately broken programs failed their specified proof goals twice. The solver did not emit witnesses for these faults. The diagnostic classifier refused 64 altered logs in each run. The [adapter checks](../wire.py) separately distinguished a short tape that returns an unchanged buffer from 18 malformed requests.

The [initial library build](build.json) stopped after 18.60 seconds on indexing and arithmetic bounds in two test helpers. The same kernel passed after repairing the tests. The library and tests took 17.33 and 24.54 seconds, then 14.04 and 20.49 seconds in the final test revision. The whole-program O3 link took 31.60 seconds and peaked at **5,432,128 KiB**. The library and test theorem actions took 4.20 and 5.32 seconds, the adapter theorem 17.23 and the verdict 6.11 seconds. Actions overlap and reuse cached dependencies. The Rust build took 0.65 seconds with different checks.

The library and adapter authors took about 855 and 303 seconds including waits for the shared lab. This excludes the reference, report, review and host orchestration. No human code repair was needed. [Reproduction](../README.md).
