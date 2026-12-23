# Repeated bonuses and floating-point order

**A base of five can give one point or two depending on how the percentage range is written.** The game uses 0.30 minus 0.10, which rounds to 0.19999999999999998. Substituting the literal 0.20 looks harmless. At the largest binary64 draw below one the original calculation reaches 1.4999999999999996, while the substitution reaches 1.5. Rounding to the nearest integer gives different awards. Row 12,825 uses that generated value on its fourth pick.

Order also matters after the individual picks have been rounded. In rows 2 and 3 the same three crit chance bonuses are added in different orders. The last digit differs.

| Ordered picks | JavaScript sum | Binary64 bits as unsigned integer |
|---|---:|---:|
| 0.03, 0.04, 0.04 | 0.11000000000000001 | 4592590756007337002 |
| 0.04, 0.04, 0.03 | 0.11 | 4592590756007337001 |

Both Rattle programs preserved these bits. Whether a later consumer displays or reacts to the difference is outside this experiment.

## How often the alternatives disagreed

The [original functions](../reference.mjs) and [integer rounding model](model.json) agreed on all 100,000 rows. We varied one rule at a time. Counts are items with at least one changed result. The rows overlap across comparisons.

| Change | Directed (39,924) | Mixed (60,076) | All |
|---|---:|---:|---:|
| Replace the ordinary percentage span with 0.20 | 3,588 | 0 | 3,588 |
| Add repeated values in reverse order | 1,058 | 41 | 1,099 |
| Round the resulting totals to hundredths again | 1,409 | 271 | 1,680 |

The directed cases include each supported slot, every combination of zero and positive values for the five filterable stats, each rarity, a non-equipment type, pool boundaries, amount ties and their adjacent values. Some combinations are deliberately unusual. The mixed cases use deterministic pseudo-random inputs. These frequencies do not estimate live play.

## What the item keeps

The main-hand pool filters the offensive stats by positive base. If there are none it restores all three. For other named slots the template pool applies even to ordinary stats with no base, which can still receive the minimum bonus of one. Fixed crit chance and crit damage use their own percentage ranges. All twelve stats appeared.

The [recorded sample](reference.json) contained 17,782 empty results and 47,466 items with repeated stat selections. A supplied roll array consumes no generator calls. Generated selections consume two per pick, 247,012 in the grid. A full epic craft at equal levels and zero luck in the separate linked check consumed nine draws. The first calculation returned attack +7, then the three stored picks produced luck +9. The independent item kernel begins after the initial three draws in that example.

## Checking changes

Both variants passed six native test groups, linked with O3 and fallback disabled, matched their checked verdicts and returned every field byte for byte. The [alternate](../controls.py) uses ordered comparisons for key equality and addition for the two draws per pick. The public clauses are unchanged.

The eleven single edits each broke their designated exact result clause twice. The solver supplied concrete assignments for dropping ranged from the fallback pool, counting one draw per pick and rolling on an empty pool. The [model](../model.py) separately recorded changed outputs for all eleven, including the eight cases where proof failure alone was inconclusive.

| Changed rule | Witness row |
|---|---:|
| Omit ranged from fallback | 4,165 |
| Swap two glove entries | 2 |
| Give an empty pool picks | 7 |
| Count one generated draw per pick | 1 |
| Activate one extra position | 1 |
| Round the selected index | 4,173 |
| Substitute the literal percentage span | 12,825 |
| Floor a fixed-range result | 4,503 |
| Allow an ordinary minimum of zero | 4,167 |
| Overwrite the prior bonus | 1 |
| Reverse addition order | 2 |

## Compute benchmark

The game projection calls the pinned pool and single-pick functions, reconstructs the output vector and replays random inputs. It includes object and pool creation and uses one installed draw callback per batch. Numeric Node, Rust and Rattle use the same recorded fields without those game objects. The whole-item TypeScript call is an untimed check. The benchmark excludes the initial craft roll and storage. The table shows median ms per 100,000 items with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 91.713 (89.820–93.516) | 95.633 (93.436–97.567) |
| Numeric Node | 9.243 (9.052–9.551) | 10.221 (10.068–10.516) |
| Rust | 2.909 (2.856–2.972) | 3.394 (3.349–3.532) |
| Rattle | 6.283 (6.171–6.506) | 7.150 (7.012–7.391) |

The game projection took **14.60×** and **13.37×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.47×** and **1.43×**. Rust was faster than Rattle in **128 of 128 ordered** and **128 of 128 shuffled** warm trials. Rattle had the lowest fresh-process median in both orders.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 127.970 | 184.432 | 142.255 | 635.896 | 166.91 |
| ordered | Numeric Node | 127.013 | 183.996 | 44.060 | 527.564 | 166.56 |
| ordered | Rust | 0.872 | 77.031 | 2.861 | 148.583 | 32.93 |
| ordered | Rattle | 0.455 | 41.237 | 6.151 | 101.119 | 28.65 |
| shuffled | Game projection | 130.240 | 187.346 | 140.047 | 622.903 | 166.91 |
| shuffled | Numeric Node | 129.172 | 186.776 | 23.453 | 498.108 | 165.45 |
| shuffled | Rust | 0.915 | 77.144 | 3.358 | 150.811 | 32.92 |
| shuffled | Rattle | 0.459 | 41.777 | 7.108 | 104.088 | 28.65 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 472,470,474,540,605. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

## Engineering cost

The [build record](build.json) uses a prebuilt compiler and local action cache. The first build stopped after 17.69 s because test loops lacked evidence for the tier bound and a nonzero predecessor. Explicit bounded test cases passed with the same kernel. That library, test and link took 16.11, 19.45 and 18.69 s. Simplification replaced two ordering comparisons by equality, displayed the packed pools in hexadecimal and moved the game replay callback setup outside the timed item loop. The final library, tests and link took 15.88, 17.66 and 14.07 s. Bazel attributed 3.511 s to the final library theorem and 5.433 s to the verdict. Rust took 0.868 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Caches and build scopes differ.

The kernel worker took about 418 s and the benchmark worker 92 s. One test repair was needed. No new human rule decision was needed. These figures exclude orchestration and review. The result supports preserving the exact calculation order when changing implementation languages. It gives no basis for a language-wide speed or labor estimate.
