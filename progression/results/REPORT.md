# Rounding a 15% boost can leave a player one XP short

With a 15% bonus, the pinned service evaluates `100 * (1 + 0.15)` as 114.99999999999999 and rounds down. At 155 XP this gives **269 XP, level 2 and zero new skill points**. Exact percentage arithmetic would reach 270, level 3 and one point. A second grant of one reaches 270 under the actual rule. This was a separate [two-step follow-up](reference.json) with synthetic storage, added after the main comparison. It is outside the benchmark. Both checked searches and the independent model agree with the service. No gameplay change was made.

The [guild definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1165-L1175) include a 15% tier. The fixture supplies the full modifier as an input. It does not establish the frequency of this combination among players.

## Which number is used where?

The service computes the base grant after efficiency, credits the boost afterward and recomputes the level. Only the base amount counts against the window. On the first grid row, 60 base XP with two 25% boosts produces 90 skill XP, level 2, one skill point and 27 character XP. The window records 60. The engine’s base projection alone would have kept the player at level 1. At 6,999 of 7,000, a raw 10,000 grant credits three and leaves 7,002 in the window. The cap stops subsequent gains until reset.

The [200,000 distinct grants](reference.json) contain 143,282 directed rows followed by deterministic mixed inputs. The counts below overlap. They describe the test set, which deliberately stresses thresholds and includes inconsistent stored levels.

| Observation | Grants |
|---|---:|
| Elapsed time caused a reset | 44,040 |
| At or above the cap after the grant | 56,124 |
| Started below the effective cap and ended strictly above it | 42,376 |
| Boost changed the credited amount relative to the window gain | 133,400 |
| Only the boosted amount triggered a level-up | 2,964 |
| More than one skill point earned | 50,704 |
| Positive raw grant and positive efficiency rounded to zero | 12,825 |
| Stored skill level above the recomputed level | 4,738 |

Applying the combined boost as an exact integer percentage after the same base rounding changes **1,832** credited amounts and **838** character gains, with **zero** changed skill levels in this grid. Row 5 credits 11,299 for 10,000 base at 13%, versus 11,300 with exact arithmetic. The extra 15% example above shows why the grid’s zero level differences do not establish equivalence.

## Proof and replay

Both searches satisfy the same [level bracket](../specs/Lib.antt) over all unsigned 64-bit totals. The [tests](../src/tests.rt) cover both sides of every threshold, half ties, backwards clocks, reset equality, cap overshoot, stale levels, extremes and a linked sequence. Seven test groups passed for each search. The [proof boundary](../README.md) includes each of the sixteen bounded grant fields. It leaves I/O, TypeScript and transactions outside the proof.

The curve grid covers every integer XP total from 0 through 1,000,001, then 500 targeted combinations including the largest safe JavaScript integer. Both O3 programs matched the pinned results on 1,000,502 curve rows, 200,000 grants and both supplemental grants. Every bit of efficiency was compared. The [integer rounding model](model.json) matched all three grids. The game uses `Math.pow` with exponent two. The contract specifies a rounded square. The observed agreement applies to the pinned runtime and tested inputs.

Each deliberate edit failed a named return obligation. The verifier printed concrete counterexamples for rejecting equality at 80 XP and resetting too late at 43,200,000 ms. These are selected terms from the two diagnostics under `ordered/progression/controls/`. Both runs produced the same assignments.

```text
reject-equal.log, returns-clause-level
`known.args.total` = `80`, `known.loop-level.level` = `1`

late-reset.log, returns-clause-exact
`known.if-now-last.value` = `0`, `known.args.now` = `43200000`
`known.args.last` = `0`
```

For the other six, a failed proof alone would be inconclusive. The following examples are from the separate model, which evaluates the altered expression on the replay input.

| Fault | Grid row | Expected | Altered |
|---|---|---:|---:|
| Charge for level one | curve 1 | 0 | 10 |
| Reject the exact level threshold | curve 81 | 2 | 1 |
| Reset only after 12 hours | grant 21,011 | 1 | 0 |
| Floor instead of rounding the base gain | grant 2 | 3 | 2 |
| Count the boost in the window | grant 1 | 60 | 90 |
| Clamp an overshoot | grant 2 | 7,002 | 7,000 |
| Keep the base level | grant 1 | 2 | 1 |
| Compute character XP from the base | grant 1 | 27 | 18 |

## Warm compute time

Each cell gives median ms per 200,000 grants with the middle 50% in parentheses. The first [panel](linear.json) uses linear search everywhere. The game worker calls the pinned calculators with dates and skill types, then applies the service’s arithmetic locally. It excludes transactions, storage and asynchronous service calls. Numeric Node uses direct arithmetic on typed arrays.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game calculators | 142.227 (140.290–144.738) | 149.699 (147.782–151.983) |
| Numeric Node | 22.007 (21.598–22.671) | 26.158 (25.726–26.620) |
| Rust linear | 9.294 (9.094–9.588) | 10.311 (10.117–10.597) |
| Rattle linear | 16.625 (16.384–17.104) | 20.254 (19.966–20.560) |

The game worker took **8.56×** and **7.39×** the time of linear Rattle in ordered and shuffled runs. Numeric Node took **1.32×** and **1.29×**. Simplifying the JavaScript work accounts for much of the initial gap. Rust was faster than both in each input order.

The second [panel](search.json) varies the algorithm in both native languages. It repeats the two linear controls in a new rotation.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Rust linear | 9.236 (9.075–9.527) | 10.251 (10.039–10.539) |
| Rust binary | 10.082 (9.878–10.371) | 12.258 (11.991–12.605) |
| Rattle linear | 16.736 (16.450–17.059) | 20.204 (19.841–20.587) |
| Rattle binary | 11.856 (11.623–12.174) | 13.696 (13.421–13.916) |

Linear Rattle took **1.41×** and **1.48×** as long as binary Rattle. In Rust the direction reversed. Binary Rust took **1.09×** and **1.20×** as long as linear Rust. Rust linear had the lowest warm median in both panels and orders. Of the 600,000 level lookups, 389,635 ended at or below level 10 and 24,164 reached 100. A shorter worst-case search need not win on this distribution. These results do not isolate compiler, memory layout or branch prediction effects.

## Fresh processes

Medians in ms except for peak memory. Filesystem caches were warm. Startup includes loading the harness and, for both Node modes, retrieving pinned blobs through Git. The Rust and Rattle programs were prebuilt. Node and Rust read whole buffers, and Rattle streams lines. Total includes setup, one pass, checksum, output, the memory probe and shutdown. Hash verification follows the timed interval. The memory figure is the worker’s Linux `VmHWM` after output and before shutdown. It excludes Git child processes.

### Linear panel

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game calculators | 123.580 | 139.017 | 205.386 | 661.583 | 176.70 |
| ordered | Numeric Node | 123.930 | 138.581 | 27.973 | 477.667 | 173.49 |
| ordered | Rust linear | 0.884 | 44.702 | 9.177 | 138.468 | 31.06 |
| ordered | Rattle linear | 0.452 | 37.365 | 16.641 | 116.303 | 29.32 |
| shuffled | Game calculators | 126.015 | 137.304 | 171.741 | 638.101 | 175.27 |
| shuffled | Numeric Node | 126.475 | 138.570 | 34.853 | 504.850 | 174.32 |
| shuffled | Rust linear | 0.874 | 45.621 | 10.298 | 148.018 | 31.06 |
| shuffled | Rattle linear | 0.452 | 39.834 | 20.179 | 123.720 | 29.32 |

### Search panel

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Rust linear | 0.913 | 45.338 | 9.224 | 141.154 | 31.06 |
| ordered | Rust binary | 0.875 | 44.562 | 10.052 | 142.640 | 31.06 |
| ordered | Rattle linear | 0.450 | 37.569 | 17.038 | 117.053 | 29.32 |
| ordered | Rattle binary | 0.448 | 37.715 | 11.760 | 112.727 | 29.32 |
| shuffled | Rust linear | 0.900 | 45.044 | 10.134 | 147.499 | 31.06 |
| shuffled | Rust binary | 0.902 | 44.711 | 12.253 | 149.258 | 31.06 |
| shuffled | Rattle linear | 0.443 | 40.224 | 19.829 | 123.084 | 29.32 |
| shuffled | Rattle binary | 0.439 | 39.705 | 13.538 | 116.950 | 29.32 |

Rattle’s lower end-to-end medians here include parsing and output differences. These timings cannot establish a player-facing latency improvement.

## Method and engineering cost

The [driver](../benchmark.py) used a Ryzen 7 5700X3D, Ubuntu 24.04 under WSL 2 and Linux CPU 15. Each panel alternates four workers in balanced positions and adjacent pairs. Each order has eight process groups with twelve discarded warmups and sixteen retained passes per group, plus one discarded and twelve recorded fresh groups. The shuffled input permutes intact grant and answer pairs with seed 20261222. Repeated measurements in a process are correlated. Across both panels all 3,792 checksum comparisons matched 366,720,378,835,872 and all 336 complete files matched, including efficiency bits. The checksum folds the high and low halves of each binary64 value with XOR. [Audit the tables](check.py) with `python3 -B progression/results/check.py`.

The [build record](build.json) uses a prebuilt compiler and a reusable local Bazel cache. The first library build took 21.28 s with 42 disk hits and 948,316 KiB maximum process RSS. Its theorem action took 3.373 s. Linear tests took 19.35 s, the separate binary test build took 19.71 s, and linking both checked programs took 22.48 s. The alternate library theorem took 3.901 s in that combined build. Individual actions can overlap. The Rust worker took 0.805 s to compile with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The build scopes and cache conditions differ.

The kernel agent took about 415 s including checks, and the benchmark-worker agent about 132 s. Each native search passed its first proof attempt. The alternative required its own invariant and termination measure, while the public conditions and tests stayed fixed. Human guidance defined the research question and review workflow. Total orchestration time, token use and human time were not measured. The useful result is that a different search could be checked against the existing rule. The fastest measured implementation was conventional compiled code.
