# A higher elite chance can demote one mob

**436 of 10,624 paired encounters lost at least one existing elite slot when the initial elite chance rose from 10% to 20%.** No paired encounter lost elites in total. In 61 of these 436 cases the total actually increased. The [pinned game](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterRolePromotion.ts) can change which mobs it promotes to meet the final-room rule.

## Six mobs, seven draws

Take three rooms of two mobs each. The first four draws are 0.8. The final two are 0.15 and 0.8. The promotion draw is 0.35, exactly at the mini-boss threshold, so the strict test fails.

| Elite chance | First two rooms | First mob in the final room | Second mob in the final room |
|---|---|---|---|
| 10% | All ordinary | Ordinary | Promoted to elite |
| 20% | All ordinary | Rolled elite | Ordinary |

In the first row nobody rolled elite, so the game promotes the latest ordinary mob in the last room. In the second row an elite is already present there. The second mob stays ordinary. Both outcomes have one elite and consume seven draws. The example is [recorded separately](reference.json) from the paired sample.

## Comparing the same tape

The [fixture](../reference.mjs) exercised all 332 ordered room layouts the pinned generator can produce. Each received 32 seeded tapes. Each tape ran twice with identical rolls and a fixed 35% mini-boss chance. We gave each layout equal weight. Four-room sites therefore account for 8,192 of the 10,624 pairs. The counts do not estimate the live frequency of any site size.

| Rooms | Pairs | Any slot changed | Lost an elite slot | Changed with same total | Fewer elites | Net extra elites |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 96 | 27 | 0 | 0 | 0 | 30 |
| 2 | 288 | 171 | 0 | 0 | 0 | 240 |
| 3 | 2,048 | 1,119 | 70 | 65 | 0 | 1,704 |
| 4 | 8,192 | 4,941 | 366 | 310 | 0 | 7,382 |
| All | 10,624 | 6,258 | 436 | 375 | 0 | 9,356 |

The first four count columns refer to pairs. “Fewer elites” counts pairs with a lower total at 20%. “Net extra elites” sums the differences in individual elite counts. The [independent calculation](../model.py) reconstructs the original roll mask from the unsigned binary64 values and uses a set of occupied positions to simulate each promotion. It identified the same changes. The [saved distribution](model.json) distinguishes a role moving to a different mob from a simple change in head count.

Setting **both chances to zero** still produced one elite on each of the 64 three-room layouts and two on each of the 256 four-room layouts. Setting only the mini-boss chance to one placed a boss in every one of those 320 layouts without changing those totals. The smaller generated sites got neither guaranteed elites nor a boss. These statements apply to generated room sizes. Empty or undersized rooms have separate rules in the [contract](../CONTRACT.md).

## What changed in the proof

The [original study](../../roles/results/REPORT.md) proved a planner given the counts and an individual slot given its rank. The [new specification](../specs/Lib.antt) starts from two ordered slices of recorded mob rolls. The first contains all earlier rooms and the second the final room. The [implementation](../src/lib.rt) proves the initial totals, strict comparisons, promotion decision, consumed count and both complete result slices. Returning from recursion supplies the numbers of later ordinary and elite positions. A cleared early elite no longer contributes to the elite rank. A reserved boss contributes to neither rank.

The caller still has to group increasing, distinct room IDs correctly. The [game probe](../game.mjs) uses nonconsecutive room labels and checks every returned label. Enabling a custom boss chance converts the comparison to an internal value of zero or one for the existing fixed gate. It consumes no additional random draw. The proof establishes the numerical model. Equivalence to the JavaScript promotion loops is empirical. Later family selection can skip assigned positions.

The two complete versions agreed with all 50,000 original sites and 393,226 adversarial mask cases, plus 22,287 rows with explicit rolls and custom chances. The mask cases cover all patterns through twelve mobs and every final split for three and four rooms, with one canonical partition of the earlier mobs and six directed examples. The earlier worker also matched both original files.

The first replay parser rejected the negative-zero encoding on an unsigned bit comparison. The game accepts either sign of zero. The corrected adapter treats the signs alike for probability tests. Four new cases compare the signs at zero and the smallest positive subnormal. The wire adapter normalizes signed zero before the kernel. Direct native tests also supply a negative zero for the elite chance, the boss chance and the promotion draw. All earlier rows are unchanged. The [wire checks](../wire.py) include two valid endpoint cases and 21 invalid rows. Both complete implementations passed four native groups, whole-program O3 verdicts and all replays. Fifteen [deliberate faults](../controls.py) failed their exact obligations twice with no concrete witnesses printed. The diagnostic checks rejected 60 damaged copies per run.

## What the extra work costs

These first two panels preserve the earlier [site wire format](../../roles/README.md). The game reconstructs individual rolls from the mask. Numeric Node, Rust and the earlier Rattle step worker can start directly from the initial mask. The new Rattle worker expands it during parsing and then compares every draw, computes the ordered role arrays and packs them back into masks on each timed pass. This is a difference in work. The separate comparison below gives all workers the individual draws.

Each row shows median milliseconds per 50,000 sites. Parentheses contain the middle 50% of warm passes. The [game panel](timing.json) ran first. The [numeric panel](numeric.json) replaced the game with a numeric Node control while keeping the same three compiled workers.

| Panel | Worker | Ordered | Shuffled |
|---|---|---:|---:|
| Game | Game projection | 93.310 (90.985–95.660) | 93.720 (91.557–95.699) |
| Game | Rust | 0.551 (0.539–0.578) | 0.560 (0.544–0.589) |
| Game | Rattle step | 0.882 (0.858–0.924) | 0.897 (0.865–0.939) |
| Game | Rattle assignment | 4.332 (4.213–4.602) | 4.358 (4.235–4.628) |
| Numeric | Numeric Node | 1.193 (1.160–1.246) | 1.195 (1.151–1.272) |
| Numeric | Rust | 0.554 (0.540–0.579) | 0.559 (0.542–0.595) |
| Numeric | Rattle step | 0.886 (0.861–0.925) | 0.913 (0.878–0.979) |
| Numeric | Rattle assignment | 4.444 (4.253–4.645) | 4.494 (4.289–4.796) |

The Node ratio compares the Node worker in that panel with the full Rattle worker. A positive percentage means the full worker took longer than the previous step-based Rattle worker. The last column counts paired passes won by the full version.

| Panel | Order | Node / full | Full time vs step | Full faster than step |
|---|---|---:|---:|---:|
| Game | ordered | 21.54× | +391.4% | 0/128 |
| Game | shuffled | 21.50× | +386.0% | 0/128 |
| Numeric | ordered | 0.27× | +401.4% | 0/128 |
| Numeric | shuffled | 0.27× | +392.1% | 0/128 |

The new version took about five times as long as the earlier Rattle worker and lost all 512 paired passes. The earlier step worker was measured only from masks, so this comparison cannot tell us how much of that gap comes from starting with a mask. The next panel repeats the numeric Node and Rust measurements with individual draws.

### Fresh processes

Median milliseconds except for peak memory. The filesystem cache was warm. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the individual worker's Linux VmHWM after output and before exit. Git child processes are excluded. Both Node modes load the pinned game modules. The native workers were already compiled.

| Panel | Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---|---:|---:|---:|---:|---:|
| Game | ordered | Game projection | 129.726 | 41.602 | 234.953 | 437.426 | 101.80 |
| Game | ordered | Rust | 0.922 | 5.276 | 0.585 | 15.916 | 5.30 |
| Game | ordered | Rattle step | 0.433 | 5.852 | 0.875 | 13.069 | 2.60 |
| Game | ordered | Rattle assignment | 0.429 | 13.260 | 4.624 | 25.114 | 10.62 |
| Game | shuffled | Game projection | 129.509 | 40.985 | 231.823 | 454.459 | 100.69 |
| Game | shuffled | Rust | 0.905 | 5.132 | 0.576 | 15.128 | 5.24 |
| Game | shuffled | Rattle step | 0.437 | 6.083 | 0.909 | 13.373 | 2.60 |
| Game | shuffled | Rattle assignment | 0.418 | 13.326 | 4.580 | 25.893 | 10.62 |
| Numeric | ordered | Numeric Node | 126.601 | 41.416 | 6.094 | 213.583 | 96.98 |
| Numeric | ordered | Rust | 0.919 | 5.396 | 0.550 | 14.999 | 5.24 |
| Numeric | ordered | Rattle step | 0.409 | 6.047 | 0.889 | 13.602 | 2.60 |
| Numeric | ordered | Rattle assignment | 0.428 | 12.340 | 4.339 | 24.021 | 10.62 |
| Numeric | shuffled | Numeric Node | 128.663 | 38.704 | 6.161 | 213.588 | 96.33 |
| Numeric | shuffled | Rust | 0.890 | 5.109 | 0.545 | 14.641 | 5.27 |
| Numeric | shuffled | Rattle step | 0.419 | 5.862 | 0.906 | 13.079 | 2.60 |
| Numeric | shuffled | Rattle assignment | 0.423 | 12.733 | 4.524 | 24.422 | 10.62 |

The new input record includes storage for twenty binary64 rolls. Its memory use is sensitive to that choice. Process results depend on parsing, output representation and initialization. They do not estimate service latency.

### How to read the panels

The [driver](../../measure/phase_benchmark.py) used [balanced rotations](../../measure/matched.py) on Linux CPU 15, Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Each panel ran in original order and then shuffled with seed 20261222, moving whole input and answer pairs together. At each order, eight process groups ran twelve discarded and sixteen retained passes each. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Passes within a process are correlated. Each panel separately matched all 1,896 checksums of 378,906,151 and 168 output files. The [reader](check.py) checks the tables and common source and executable hashes.

## Starting every worker from the same draws

The [third comparison](../expanded.py) expands the same original masks to binary64 rolls during parsing for all workers. A rolled elite uses zero and an ordinary mob uses exactly 0.10. Every timed worker now performs the individual threshold tests. The original game reads those values through its callback. Numeric Node and Rust form masks inside the timed loop and then apply the existing bit operations. The full Rattle executable is unchanged. All four still return the same two masks, draw count and three elite counts.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 93.980 (91.273–97.272) | 94.107 (91.520–98.148) |
| Numeric Node | 2.366 (2.227–2.580) | 2.438 (2.348–2.629) |
| Rust | 1.096 (1.069–1.135) | 1.104 (1.075–1.155) |
| Rattle assignment | 4.347 (4.188–4.544) | 4.416 (4.225–4.738) |

With the draws supplied equally, **numeric Node and Rust each beat the full Rattle implementation in all 256 warm comparisons**. Full Rattle took 1.84× and 1.81× the numeric Node time and 3.97× and 4.00× the Rust time in original and shuffled order. The original game was slower than all three. The result limits the earlier [28-workload finding](../../evidence/README.md) that the Rattle kernel always led numeric Node on those workloads. The Node controls store a separate Float64Array per row. Rust and Rattle hold twenty values inline. Rattle also builds per-position role arrays before packing the masks. We did not measure the separate effects of these choices or the repeated scans, so the cause of the remaining gap is open.

Fresh processes with the same measurement protocol follow.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 126.795 | 87.958 | 244.855 | 500.221 | 171.73 |
| ordered | Numeric Node | 121.790 | 88.009 | 10.398 | 273.565 | 160.44 |
| ordered | Rust | 0.876 | 9.838 | 1.016 | 21.152 | 12.90 |
| ordered | Rattle assignment | 0.432 | 12.794 | 4.520 | 24.465 | 10.62 |
| shuffled | Game projection | 127.027 | 87.933 | 244.638 | 505.008 | 170.53 |
| shuffled | Numeric Node | 126.794 | 90.238 | 10.147 | 276.544 | 160.47 |
| shuffled | Rust | 0.904 | 10.010 | 1.058 | 22.063 | 12.92 |
| shuffled | Rattle assignment | 0.454 | 13.384 | 4.292 | 24.654 | 10.62 |

The [third panel](expanded.json) used the same grids, CPU and rotations and matched another 1,896 checksums and 168 files. The program generator checks each edit is unique in the original control sources, leaving them unchanged on disk. The audit can reproduce both generated source hashes with `--verify-sources`. All three panels use the original site distribution with the two canonical roll values. The more varied custom chances were tested outside the timed loop.

## Build and authoring effort

The [first library and tests](build.json) passed in 23.23 and 24.20 seconds. Removing an unused import and checking again took 16.32 and 22.02 seconds. The first replay linked in 19.08 seconds. The corrected parser linked in 17.58 seconds, peaking at 1,401,016 KiB. The final library and test theorem actions took 4.18 and 7.56 seconds and the replay theorem and verdict 5.03 and 5.48 seconds. Actions can overlap and reuse cached dependencies. Both Rust controls used rustc 1.99.0-nightly (d453bdd8f, 2026-08-14) with `--edition=2021 -C opt-level=3 -C target-cpu=x86-64-v3`. Compilation took about 0.65 seconds each with different assurance.

The library author took about 289 seconds and the replay author 333 seconds including tool waits. This excludes the later parser correction, independent game comparisons, benchmark preparation, report and review. No human code repair was needed. [Reproduction](../README.md).
