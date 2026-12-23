# Same events, different next draw

**485 split explorations produced the same visible events as one uninterrupted call but consumed a different number of draws.** Comparing event lists alone would miss that difference. The [checked continuation](../src/lib.rt) preserved the complete numerical trace, draw count and ending flags on all 2,363 split cases.

## Two ways to run 200 turns

In the [first fixture](reference.json) both an exit and a world event appear on turn one. Each is discoverable only once per call to the [game simulation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/probabilityModel.ts#L112-L176). The next 99 turns each use four rolls. By the end of turn 100 the simulation has consumed 402 draws.

| How the remaining 100 turns start | Additional events | Total draws |
|---|---|---:|
| Uninterrupted | Ambush and site on turn 102 | 802 |
| Resume at draw index 402 with both opportunities disabled | Ambush and site on turn 102 | 802 |
| New game call at the same draw index | Second exit and event on turn 101 | 804 |

Draws 406 and 407, counted from zero, are both zero. For an uninterrupted run they are the first two checks of turn 102. For a new call they are the fifth and sixth checks of turn 101. The new call starts with exit and event enabled again. It uses the same tape and rates throughout. A new call here means a second invocation of the pure function. No live request, zone change or reward processing is simulated.

## Scope of the observation

The [new grid](../reference.mjs) exercises all four combinations of the two ending flags, zero-length and full-length segments, strict threshold neighbors, and all cut positions for a 16-turn run. Three seeded sets each consist of 512 simulations with 200 turns split after 100. They use the same default multipliers and different exit rates.

| Input set | Runs | Event lists differ | Draw counts differ | Two exits | Two events |
|---|---:|---:|---:|---:|---:|
| Directed cases | 827 | 1 | 460 | 1 | 1 |
| No exit | 512 | 4 | 4 | 0 | 0 |
| Exit rate 0.001 | 512 | 33 | 46 | 3 | 0 |
| Exit rate 0.02 | 512 | 430 | 443 | 391 | 0 |
| Total | 2,363 | 468 | 953 | 395 | 1 |

The [model](model.json) counts the 485 hidden differences directly by testing both conditions on each split. Ending flags differed across 582 runs. Restarting consumed 40,688 more draws in aggregate. These counts describe a deliberately constructed grid. They provide no incidence estimate for real sessions.

The complete game and the two-call restart each ran against the same original stream. The checked worker ran one segment, retained its exact consume count and flags, then executed both ways of processing the suffix. It matched the uninterrupted game when resuming and the two fresh game calls when restarting. The 2,363 rows contain 359,954 requested turns. Prefix states are ordered as neither enabled, event only, exit only and both enabled, with 114, 1,169, 188 and 892 examples respectively.

## What changed in the proof

The [previous implementation](../../exploration/results/REPORT.md) already proved each rate, per-turn decision, state update and draw cost. Its replay loop decided when to advance and where to store each mask.

The [new theorem](../specs/Lib.antt) relates the **entire mutable output slice** to the ordered list defined by induction. For any valid initial flags, at most 2,500 output positions and a tape with six values of capacity per position, the result must have the exact final flags and consume between four and six draws per turn. Each recursive call removes one output slot and drops exactly the consumed draws. The [size rule](../proofs/Invariants.antt) proves termination. The optimized form also proves that the returned count minus the supplied running count is the count for the remaining slice. The travel theorem maps every draw to its corresponding zero or one and returns the length.

One mask encodes the six outcome types in the original per-turn order. Both the earlier game fixture and the [new one](../game.mjs) reconstruct that order and compare it to the actual JavaScript outcomes. The original 4,096 explorations cover 213,480 turns and 1,087,043 consumed draws. The original 1,024 travel tapes cover 104,625 turns with 4,224 ambushes.

We [changed every unused draw](../padding.py) and reran the compiled worker. This replaced 193,837 draws across 2,664 original sessions and 202,177 draws across 1,175 split cases. For a split we preserved the longer of the two prefixes consumed by resuming and restarting. Both output files remained byte-for-byte identical to the game results.

The library proves the traversal relative to its numerical rules. Mapping JavaScript objects to rates, translating masks to objects and splitting calls at the correct boundary remain empirical. The buffer contract requires six available values per remaining turn. It does not model a stream that blocks while waiting for the next draw.

## Warm comparison

Median milliseconds per 4,096 original exploration sessions. Parentheses show the middle 50%. The same input and output files and the same compiled step-only Rattle and Rust workers are used as in the original exploration benchmark. Both Rattle workers calculate rates, masks, cursor and final flags. The game constructs and sorts outcome objects and the worker projects those back to the same integers. The split and travel grids are outside the timed loop.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Original game | 7.140 (6.864–7.543) | 7.163 (6.798–7.646) |
| Rust | 0.698 (0.669–0.763) | 0.720 (0.673–0.771) |
| Rattle step | 0.851 (0.823–0.909) | 0.842 (0.813–0.897) |
| Rattle traversal | 0.889 (0.851–0.939) | 0.899 (0.869–0.948) |

The game path took 8.03× and 7.96× the time of the full checked traversal. Against the earlier Rattle loop the new medians were **4.4% higher ordered and 6.8% higher shuffled**. This compares different implementations with different proof coverage. It cannot isolate a runtime cost from the act of proving code. Rust was fastest by median in both orders.

### Changing how the draw count is carried

The first verified version adds the step cost after returning from the recursive call. The optimized version passes the running count into the next call. The public mathematical result is identical. A [second panel](cost.json) reconstructed the [original body](../initial.rt) and termination rule and checked their hashes. The first executable matched the one originally linked. The other three controls were the earlier Rattle loop, the optimized traversal and Rust.

| Order | Earlier loop ms | Initial recursion ms | Optimized ms | Time saved vs initial | Initial / optimized group ratios | Optimized faster |
|---|---:|---:|---:|---:|---:|---:|
| Ordered | 0.823 | 1.433 | 0.871 | 39.2% | 1.563–1.763 | 128/128 |
| Shuffled | 0.838 | 1.418 | 0.861 | 39.3% | 1.577–1.761 | 128/128 |

The optimized version won all 256 paired passes against the first recursion. The improvement was large enough to make it the default. Exact functional agreement alone predicted neither the size nor direction of the performance difference.

### Fresh process results

Medians in ms except worker peak memory. The filesystem cache was warm. The game worker loads the pinned JavaScript modules through Git. The native workers were already compiled. The total includes startup, parsing, buffer setup, first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the worker's own Linux VmHWM before exit, excluding Git child processes.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Original game | 124.940 | 357.375 | 32.443 | 541.005 | 132.87 |
| ordered | Rust | 0.906 | 53.933 | 0.705 | 62.633 | 36.91 |
| ordered | Rattle step | 0.441 | 41.009 | 0.852 | 46.365 | 15.36 |
| ordered | Rattle traversal | 0.445 | 41.407 | 0.894 | 46.911 | 15.34 |
| shuffled | Original game | 128.774 | 353.336 | 21.179 | 528.491 | 132.99 |
| shuffled | Rust | 0.895 | 54.035 | 0.727 | 62.529 | 36.92 |
| shuffled | Rattle step | 0.443 | 39.654 | 0.900 | 45.615 | 15.34 |
| shuffled | Rattle traversal | 0.453 | 42.540 | 0.933 | 48.334 | 15.33 |

Both panels used [matched rotations](../../measure/matched.py) pinned to CPU 15 on Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Per order, eight process groups each ran twelve discarded and sixteen retained passes. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Within-process timings are correlated. Ordered inputs ran first. Seed 20261222 permuted intact pairs. Each panel matched 1,896 checksums of 1,307,279 and all 168 full output files. [First panel](timing.json), [comparison driver](../cost.py) and [reader](check.py).

## Verification effort

The initial implementation, a second form using range slicing and a different travel count, and the optimized version each passed the same six native test groups, including 2,500 turns and a split after 100. The whole-program verdicts passed at O3 with fallback disabled. The [fault controls](../controls.py) target silent flag resets, stale output, wrong tape positions, bad rates and travel counts. All fourteen edits reached the required proof failures twice on the final code. The diagnostic checker refused 56 corrupted copies per run. These are rejected obligations, without a claim of a generated counterexample for every fault.

The [build record](build.json) includes an initial failure after 33.10 seconds on three test-function obligations. The traversal implementation stayed unchanged while the tests were repaired. With cached dependencies the first successful library, tests and link took 13.46, 23.58 and 18.21 seconds. The optimized version took 17.69, 22.16 and 15.46 seconds. The final link peaked at 1,411,516 KiB. The library and test theorem actions took 4.24 and 8.00 seconds and the final verdict action took 6.15 seconds. The adapter theorem took 5.79 seconds in the initial link and was reused. Actions can overlap. Rust compilation took 0.64 seconds in the first reported panel with a different assurance level.

The generation task for the initial proof took about 687 seconds including tool use and waits. It excludes testing the game, constructing the adapter, discovering and verifying the faster version, reporting and review. No human code repair was needed. [Reproduction](../README.md).
