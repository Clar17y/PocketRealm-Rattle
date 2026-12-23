# The right number of elites in the wrong rooms

Consider four rooms with one mob each. Only the first mob rolled elite. A mini-boss cannot fit in a final room with one mob. The game still takes the promotion draw.

1. The single earlier elite moves from room 1 to room 4.
2. Four rooms require two elites when space permits. The latest remaining ordinary mob is in room 3. It becomes the second elite.
3. The final elite rooms are **3 and 4**. A variant that copies the initial elite into room 4 would instead leave elites in **1 and 4**.

Both versions give two elites and use five draws. The actual masks are 12 versus 9, with the first slot at the low bit. This is a deliberately sparse test layout. The ordinary four-room generator puts two to five mobs in every room. Checking only head counts would miss the difference.

## Linked layouts and role assignments

The [game reference](reference.json) exercised all 332 legal ordered room-size combinations. Small sites have three layouts, medium sites have nine, and large sites have 64 three-room and 256 four-room layouts. The linked grid includes all 332 and adjacent draws around 1/3, 1/2, 2/3 and the 0.35 mini-boss cutoff. Six extra layout rows exercise the two other large-room cutoffs at 1/4 and 3/4, with both adjacent values. Each original assignment is compared with the result of reconstructing per-mob rolls from an initial mask. A win is represented by zero and a miss by the exact 0.10 cutoff. Role choices depend on these comparisons, so the mask is sufficient for the declared rates.

| Check | Cases | Result |
|---|---:|---|
| Normal versus site elite roll | 10,008 | Strict cutoffs of 0.05 and 0.10 |
| Size and mob draws | 50,000 | All 332 layouts, up to 20 mobs |
| Additional large-room cutoffs | 6 | Three draws per boundary, repeated across four rooms |
| Assignments on those layouts | 50,000 | 16,164 changed from the initial roles |
| Separate adversarial assignments | 393,226 | Every mask compared by final slot and draw count |

The linked layouts and assignments consumed 533,825 draws in total, counting only requested values. Of these 50,000 assignments, 5,844 selected a mini-boss and 607 replaced an initial elite with that mini-boss. In 9,218 cases at least one earlier elite no longer occupied its initial slot. No generated four-room site ended below the two-elite minimum.

The adversarial grid contains six directed cases plus all initial bit patterns through twelve mobs, every split between earlier and final positions, three or four rooms, and a mini-boss draw of zero or exactly 0.35. For each split the earlier mobs use one canonical room. This enumerates the specified mask and split combinations, without claiming every partition of the earlier rooms, every draw or all 20-mob inputs. Three additional boundary observations follow.

* An empty final room can cause another earlier mob to be promoted even if two earlier elites already exist. The game still consumes the extra draw.
* With a two-mob final room, the last mob can lose its original elite status to become a mini-boss. The other mob is then guaranteed elite.
* A site with no assignments consumes no draws, even with four empty rooms.

## Formal and empirical evidence

The [plan](../src/lib.rt) computes the final elite counts without repeatedly scanning for a candidate. It proves section capacity, the upper bound on total elites plus the boss, and at most 21 draws in the role phase. The per-position function selects rightmost promotions and demotions within a section. The [adapter](../replay/src/main.rt) groups earlier slots and the last room, reserves any boss and accounts for clearing a sole earlier elite before placing the remaining roles.

The [independent model](model.json) instead updates sets of positions. Both Rattle variants and that model matched all five grids. The adapter’s grouping and rank calculations have replay evidence. A proof relating arbitrary JavaScript execution to the count model remains outside the [contract](../CONTRACT.md).

The following are sensitivity checks in the independent model on the 393,226 adversarial rows. The four alternatives are evaluated separately.

| Alternative | Changed assignments |
|---|---:|
| Skip the extra promotion for an empty last room | 32,535 |
| Copy the sole earlier elite instead of moving it | 463 |
| Skip the four-room minimum | 1,537 |
| Leave earlier elites in place when final slots are available | 229,682 |

These counts are separate from the native [proof challenges](../controls.py). Eleven single edits failed their designated return clauses twice. The solver printed assignments for charging a fixed-room draw, failing to activate at three rooms, leaving the sole earlier elite in place, skipping empty-room pressure and omitting the minimum. The remaining failures concerned equality, the site rate, the large-room range, a two-mob boss, right-rank boundaries and demotion. Each failure is evidence about a proof obligation. Only a witness establishes an actual output difference.

Both variants passed six native test groups and matched their whole-program O3 verdicts with optimization fallback disabled. The alternative uses explicit guards around subtraction and a branch-based activation rule.

## Compute benchmark

Each timed row starts with the room sizes, the initial elite mask and one recorded mini-boss value. It excludes room generation. The [game projection](../game.mjs) reconstructs canonical per-mob draws, invokes the original assignment code, checks length and room order, and packs the resulting objects. All other workers start with the mask directly. Numeric Node and Rust move bits. Rattle uses the count plan and reconstructs changed sections by position. Its adapter computes the prefix and suffix sizes during parsing and checks bounds in the timed path. The table shows median ms per 50,000 assignments with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 90.878 (89.469–92.469) | 90.661 (89.155–92.742) |
| Numeric Node | 1.159 (1.138–1.193) | 1.171 (1.141–1.200) |
| Rust | 0.551 (0.534–0.573) | 0.548 (0.536–0.568) |
| Rattle | 0.878 (0.859–0.912) | 0.884 (0.864–0.919) |

The game projection took **103.51×** and **102.59×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.32×** and **1.32×**. Rust won **128 of 128 ordered** and **128 of 128 shuffled** paired warm trials. Most of the apparent gain versus the game path also occurs when changing the data representation in JavaScript. The direct numeric workers are the more useful comparison. The algorithms differ, so even this comparison cannot isolate code generation or formal verification.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 118.803 | 38.549 | 223.282 | 418.105 | 101.85 |
| ordered | Numeric Node | 119.203 | 37.833 | 5.806 | 197.869 | 96.03 |
| ordered | Rust | 0.836 | 4.978 | 0.558 | 14.625 | 5.27 |
| ordered | Rattle | 0.416 | 5.897 | 0.876 | 12.776 | 2.60 |
| shuffled | Game projection | 125.616 | 41.106 | 220.442 | 426.001 | 101.75 |
| shuffled | Numeric Node | 125.039 | 41.601 | 6.111 | 211.475 | 96.64 |
| shuffled | Rust | 0.835 | 5.128 | 0.554 | 15.137 | 5.30 |
| shuffled | Rattle | 0.412 | 5.781 | 0.885 | 12.991 | 2.59 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 378,906,151. The checksum sums all six integer outputs. All 168 output files matched in full, including every elite and mini-boss position. [Raw data](timing.json) and [reader](check.py).

## Effort and build cost

The [first two builds](build.json) stopped after 18.43 and 12.77 s on missing bounds in test helpers for indexing, accumulation and combined draw use. Explicit bounds made the test cases checkable without changing the library. The first successful library, tests and link took 14.51, 19.81 and 18.06 s. Simplifying nested guards preserved the outputs. The final library, tests and link took 15.88, 17.80 and 12.52 s. The final library theorem and verdict actions took 3.489 and 5.321 s. Rust compiled in 0.619 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The prebuilt compiler, reused action cache and different build scopes limit cost comparisons.

The kernel agent took 486 s including checks and the benchmark agent 88 s. No human rule decision was required. This excludes orchestration and review. A faster assignment kernel alone says little about the time to create a playable encounter, which also requires selecting templates and many other operations.
