# Crafting uses one draw to choose a tier and more to fill the item

At equal levels with no luck or Champion bonus, the critical, rare and epic cutoffs are 5%, 0.5% and 0.05%. The **same draw** is compared against all three. A draw of 0.002 produces a rare item. An independent 0.5% roll after a critical hit would implement a different rule.

On success the first [engine call](../game.mjs) already sampled a stat and a percentage. The craft service then asks for another pair for each slot and uses that second result. The [recorded examples](reference.json) below use a main-hand weapon with 70 attack, 20 accuracy and 10 luck. They use fixed later draws to make the distinction visible. Repeated draws of the same stat accumulate.

| Case | First draw | Initial bonus | Subsequent result | Total draws |
|---|---:|---|---|---:|
| Ineligible | unused | none | none | 0 |
| Eligible miss | 0.05 | none | none | 1 |
| Uncommon | 0.02 | attack +7 | luck +3 | 5 |
| Rare | 0.002 | attack +7 | luck +6 | 7 |
| Epic | 0.0002 | attack +7 | luck +9 | 9 |

The [two calls](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L161-L181) were reproduced with the original game functions and a controlled source of randomness. The proof covers draw counts and tiers, while the bonus values above are observations. No item was persisted. Removing the first two bonus draws would change the alignment of an existing tape even if it preserved a marginal distribution.

## Correctness

The original and alternate Rattle programs both matched the game on **240,000 paired rows**. Each supplies a gathering decision and a crafting decision on the same initial draw. All seven binary64 chances, both win indicators, rarity and two draw counts were compared. The grid includes 106,321 gem wins and 121,362 eligible items. It exercised all five draw counts.

A separate 4,096 gem batches consumed 326,032 draws and returned 65,422 wins. Counts cover lengths 0 through 128 and one length of 65,536. Replaying through the optional array parameter and through the random callback produced the same counts. Both checked programs matched every batch. The [slice proof](../proofs/Invariants.antt) covers the count for an arbitrary supplied slice.

There were 10,452 exact gem ties. Eligible crafts included 5,227 critical, 5,226 rare and 5,226 epic equalities, with overlap when two chances were zero. Equality at a critical cutoff misses. At an ordinary positive epic cutoff it falls through to the rare test.

### What happens with one final rounding?

The [independent model](../model.py) uses signed integer fractions rounded to binary64 after each game operation. It matched every decision, chance and batch and replayed a linked sequence of 4,096 crafts which consumed 6,618 values. Its comparison variant instead keeps the rates, clamps and multiplier as exact fractions until rounding each final cutoff once to binary64. At least one cutoff differed on 95,305 rows.

| Sample | Rows | Changed gem outcomes | Changed craft tiers |
|---|---:|---:|---:|
| Directed boundary cases | 129,319 | 608 | 2,620 |
| Linked craft sequence | 4,096 | 0 | 0 |
| Mixed inputs | 106,585 | 0 | 0 |

All observed decision changes were on targeted inputs. These include the exact threshold and adjacent representable values, signed level gaps and zero-probability boundaries. The later mixed draws alone would have missed the differences. The table cannot estimate how often players encounter them.

### Challenges to the proof

Six native test groups passed, including a 22-value trace whose five items consume 0, 1, 5, 7 and 9 values in succession. The [alternative implementation](../controls.py) sums a proved 0/1 result per draw and combines eligibility with the critical check. It retained the original clauses and loop invariant. Both whole-program O3 binaries matched their verdicts with fallback disabled.

Ten bad variants failed the expected proof obligations twice. Counting equality in a batch failed the preserved loop invariant. Ignoring the discarded bonus failed the initial and complete count clauses. The remaining eight failed their precise helper results. None supplied a concrete solver assignment. The [independent examples](model.json) show an observable difference for each edit.

| Edit | Row | Expected → changed |
|---|---|---|
| Accept equality on a single gem draw | roll 12 | 0 → 1 |
| Accept equality in a batch | batch 3 | 1 → 2 |
| Ignore the level surplus | roll 56,538 | 0.035 → 0.03, rounded |
| Clamp the signed craft gap to zero | roll 6 | 0.01 → 0.05 |
| Omit the post-boost ceiling | roll 486 | 0.50 → 0.55 |
| Accept a critical tie | roll 4 | common → uncommon |
| Accept an epic tie | roll 7 | uncommon → epic |
| Accept a rare tie | roll 7 | uncommon → rare |
| Ignore ineligibility | roll 5 | common → epic |
| Skip the discarded bonus | roll 1 | 5 → 3 draws |

## Performance

Times are ms per 240,000 paired decisions. Warm values are medians with the middle 50% in parentheses. Only compute and output stores are timed in this table. Each row carries a draw resolved in advance, including the rows from the linked sequence. Shuffling changes their order. These timings exclude the gem batch loop and the work of advancing the random tape between crafts.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game functions | 97.784 (94.912–100.917) | 98.676 (96.452–101.272) |
| Numeric Node | 6.510 (6.370–6.850) | 9.632 (9.478–9.897) |
| Rust | 1.667 (1.613–1.750) | 2.505 (2.467–2.578) |
| Rattle | 4.545 (4.457–4.731) | 7.283 (7.163–7.448) |

The game functions took **21.51×** and **13.55×** the Rattle time in ordered and shuffled runs. That worker also constructs item inputs, resolves a slot pool, computes pre-multiplier chances separately and samples an initial bonus on a hit. It uses explicit values and calculates the eventual draw count locally. It does not run the second bonus call during timing. The other workers start with an eligibility flag and compute only the requested fields.

The more comparable numeric Node worker took **1.43×** and **1.32×** the Rattle time. Rust was faster than Rattle in 128 of 128 ordered and 128 of 128 shuffled warm trials. This experiment gives no evidence of a throughput advantage over conventional optimized native code.

### Fresh processes

Medians in ms except for peak memory. The filesystem cache was warm. Both Node modes load the pinned modules using Git. Rust and Rattle were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory probe and exit. Output hashing follows the timing. Peak is the worker’s own Linux `VmHWM` after output and before shutdown. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game functions | 128.906 | 79.445 | 141.171 | 562.799 | 154.60 |
| ordered | Numeric Node | 130.437 | 79.469 | 14.023 | 442.581 | 153.29 |
| ordered | Rust | 0.907 | 22.393 | 1.533 | 121.513 | 27.70 |
| ordered | Rattle | 0.464 | 27.859 | 4.457 | 115.299 | 25.95 |
| shuffled | Game functions | 126.290 | 82.420 | 144.670 | 573.362 | 154.92 |
| shuffled | Numeric Node | 127.691 | 83.430 | 14.344 | 445.703 | 153.56 |
| shuffled | Rust | 0.939 | 24.263 | 2.464 | 126.733 | 27.70 |
| shuffled | Rattle | 0.457 | 28.692 | 7.244 | 118.063 | 25.95 |

The native fresh totals include different parsers and output formatters. No application request or database call was timed.

### Protocol and effort

The [shared driver](../../measure/matched.py) pinned all processes to Linux CPU 15 on a Ryzen 7 5700X3D running Ubuntu 24.04 under WSL 2. Per order there were eight groups with twelve discarded warmups and sixteen measured passes apiece, then thirteen fresh groups with the first discarded. Worker positions and immediate neighbors were balanced. Warm passes in one process are correlated. Shuffling permuted intact pairs with seed 20261222. All 1,896 checksums matched 3,307,324,167,197,714. Each chance contributes the XOR of its two unsigned 32-bit halves. All 168 complete outputs matched, including every chance bit. [Raw samples](timing.json) and [reader](check.py).

The [build log summary](build.json) uses a prebuilt compiler and local Bazel cache. The initial library took 21.04 s with 42 disk hits and a peak process RSS of 992,792 KiB. The smoke test build took 19.51 s. Expanded tests first failed after 12.68 s because the test’s separate running sum lacked a proof of overflow safety. The replacement checks the five individual results and their sum against the batch. No change to the actual counting kernel was necessary. The final library and tests took 12.29 and 18.97 s. The library theorem action took 3.486 s. The checked link took 16.16 s including a 5.364 s verdict action. Rust took 0.588 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The build scopes differ.

The kernel agent took about 430 s including checks and the benchmark worker agent about 89 s. A test needed one repair. No additional human rule decision was required. These timings exclude orchestration and review. The experiment does not measure total labor or prove a language-wide productivity gain.
