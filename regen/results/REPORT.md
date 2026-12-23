# A verified read, a missed fault and two native implementations

22 December 2026 · One million synthetic PocketRealm requests per batch

Both Rattle algorithms passed the same [read contract](../CONTRACT.md) and both replay grids. A one-line error in rounding the remaining wait escaped all 28 original calculator tests, failed a proof and changed 421,750 rows on the first grid. The [control results](../README.md#where-the-tests-and-proofs-disagree) include the verifier's inputs and two regression tests.

The performance result depends on what we compare. In original order, replacing the TypeScript game API with direct numeric JavaScript reduced the median from 40.037 to 8.105 ms per million requests. Rust and Rattle both took about 3 ms. Their ranking reversed after shuffling.

## Warm computation

Each cell gives a median in milliseconds with the middle 50% in parentheses. The two throughput columns use millions of requests per second.

| Implementation | Original order | Shuffled | Original throughput | Shuffled throughput |
|---|---:|---:|---:|---:|
| [PocketRealm TypeScript API on Node](../../measure/regen-node.mjs) | 40.037 (39.440–41.008) | 55.904 (55.180–56.883) | 24.98 | 17.89 |
| Direct numeric JavaScript on Node | 8.105 (7.902–8.378) | 22.155 (21.926–22.525) | 123.38 | 45.14 |
| [Rust](../../measure/regen-rust.rs) | 3.096 (2.903–3.293) | 10.203 (10.046–10.398) | 322.96 | 98.01 |
| [Verified Rattle](../src/lib.rt) | 3.176 (3.071–3.346) | 9.040 (8.881–9.221) | 314.88 | 110.62 |
| [Verified Rattle, alternative](../alternative.rt) | 3.360 (3.236–3.570) | 9.569 (9.424–9.790) | 297.59 | 104.51 |

- Dividing the unrounded game API median by the original Rattle median gives **12.61× ordered and 6.18× shuffled**. Across ten process groups the ratios ranged from 12.11× to 13.45× and from 6.09× to 6.30×. Rattle finished first in all 400 pairwise comparisons with the API.
- For numeric JavaScript the corresponding ratios were **2.55× and 2.45×**. The API uses a reusable Date, multiple calls to the pinned functions and a second snapshot below the cap. The control changes those factors together. It cannot isolate a cost for any one of them.
- Rust's ordered median was 0.079 ms below Rattle's, with overlapping quartiles. Rattle won 70 of those 200 comparisons and 200 of 200 after shuffling. Shuffled Rattle saved 1.163 ms per million relative to Rust. These implementations use different optimizers and source expressions. Neither result establishes a general compiler advantage.
- The alternative took about 5.8% longer in each order. Its value here is demonstrating that a different implementation can satisfy an unchanged rule.

The ordered warm difference between the game API and Rattle is **36.86 ms per million requests**, or about 37 ns per row averaged over a batch. This does not predict the latency of one request. No HTTP, persistence, entitlement lookup, network, interprocess call per row or database transaction ran inside these loops.

## Fresh processes and memory

Each value is the median of 20 fresh launches, in ms except for memory. The filesystem cache was warm. Startup ends at the worker's first message. Parsing covers input loading, validation and conversion. The first computation is timed inside the worker. Total wall time includes output initialization, checksum, TSV formatting and writing, parent control messages, the memory probe and shutdown. It excludes the subsequent output digest check. Phase medians need not sum to the total.

| Original order | Startup | Parse | First compute | Through exit | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Game API | 107.832 | 144.249 | 58.393 | 501.096 | 201.68 |
| Numeric Node | 107.175 | 144.259 | 10.604 | 458.530 | 201.84 |
| Rust | 0.876 | 69.719 | 3.093 | 186.702 | 73.76 |
| Rattle | 0.388 | 105.657 | 3.232 | 201.887 | 53.70 |
| Alternative | 0.401 | 106.279 | 3.418 | 201.407 | 53.70 |

| Shuffled | Startup | Parse | First compute | Through exit | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Game API | 108.636 | 154.245 | 65.158 | 577.405 | 224.90 |
| Numeric Node | 109.920 | 153.664 | 25.868 | 540.779 | 224.82 |
| Rust | 0.913 | 82.741 | 10.232 | 215.891 | 73.78 |
| Rattle | 0.427 | 117.290 | 8.921 | 226.950 | 53.70 |
| Alternative | 0.401 | 120.237 | 9.521 | 228.455 | 53.70 |

The game API to Rattle wall-time ratios were 2.48× and 2.54×. Fresh worker peak memory was 73.4% and 76.1% lower with Rattle. We read each worker's own Linux `VmHWM` after flushing the output, before shutdown. This measures the entire process. Rust and Node read the input file into memory and Rattle streams it. Both Node modes load the original TypeScript directly. These choices affect startup, parsing and memory.

## Cost of checking and building

The compiler was already available. The original bootstrap took 3 h 24 min. The first checked regeneration library build in a new Linux workspace took **287.94 s**, including dependencies. GNU time recorded a maximum of 8,970,028 KiB for a process in that job. Checked boundary tests took another 18.52 s and the linked replay 20.25 s. The replay executable matched its verified verdict.

With dependencies and the read rule already built, the final original [O3 benchmark executable](../bench/BUILD.bazel) took **17.55 s** to build and check. Its Bazel profile shows theorem actions of 2.537 s for the test configuration and 4.432 s for the normal configuration, and 5.090 s for the executable verdict. These action times can overlap. They include tool work beyond proof search. The timed harness subsequently spent 9.398 s checking the up-to-date target, with 70 cache hits. Building the alternative library and O3 worker together took 19.416 s. The conventional Rust worker compiled in 0.485 s. The tools, cache states, linkage and assurance differ substantially.

The original and alternative read algorithms each passed on the first native attempt with the default tactic. No manual proof repair or product decision was required. Deliberately failing controls are separate experiments. We did not collect complete model-token counts, human review time or a randomized authoring comparison. The original implementation agent received the fixed contract and example inputs separately from the reference outputs. The alternative author had access to earlier results. The two attempts do not estimate relative productivity or maintainability.

## Reproduction and limits

From the repository root run `python3 regen/results/check.py` to audit the [saved samples](samples.json), the expected source list and checksum formats, sample counts, positions, adjacent pairs and plausible timings. Add `--verify-sources` to compare source files in the current checkout with their recorded hashes. The script prints medians, inclusive quartiles, throughput and per-group ratios. It cannot establish correctness of a binary from timings alone.

For a new measurement follow the [root setup](../../README.md#reproduce-from-source) and use a Linux filesystem. The recorded host used a Ryzen 7 5700X3D under Ubuntu 24.04 on WSL 2. The Rust control used rustc 1.99.0-nightly (`d453bdd8f`), edition 2021, opt-level 3 and x86-64-v3. The Rattle executables used whole-program O3 with fallback disabled. Both versions used the same [worker](../bench/src/main.rt).

```bash
bash scripts/prepare.sh
bash scripts/verify-regeneration.sh
bash scripts/benchmark-regeneration.sh
python3 regen/results/check.py ordered/regeneration.json --verify-sources
```

The [harness](../../measure/regeneration.py) uses the same million distinct six-field inputs, first in generator order and then shuffled as intact input-answer pairs with seed 20261222 and new row IDs. There are 574,000 full reads, 426,000 waits, 276,144 rejected spends, 113,189 exact spends and 610,667 successful spends leaving a positive balance.

Each worker holds five 64-bit numeric inputs and four signed 32-bit outputs per row. The tier determines the cap after validation. Workers read and write the reusable arrays once per pass. One Linux CPU (15) ran the workers in turn. In each order ten groups of five processes ran 20 warm-ups and 20 timed passes. A balanced rotation places each engine in every position twice per ten sequences and gives each ordered neighbour pair equal frequency. Fresh measurements follow a discarded group. The ordered series always precedes the shuffled series, so run order and machine conditions can affect the comparison.

All 4,210 passes, including discarded passes, returned the expected sum of 23,820,629,378,646 outside the warm timer. Each of 310 workers wrote a complete file matching the pinned or permuted output digest. A sum is a weaker check than a whole-file comparison. Repeated passes within a worker are correlated. These are descriptive microbenchmarks on one machine.

The proof adds evidence about the specified reads across their bounded domain. The replay adds evidence about matching this game. The timing shows that native code and simpler algorithms can each help. **The results support another bounded experiment, with no basis yet for rewriting the game engine or deploying the research compiler.**

## Repeat from a clean export

A [second run](replication.json) on the same host used the documented module layout and regenerated both reference grids. The compiler, all five worker digests, ten recorded source digests and both input and expected digests matched. The integrated check also reproduced the replay executable exactly. All controls and the earlier spending workflows passed. The following medians are separate from the first run.

| Warm ms per million | Game API | Numeric Node | Rust | Rattle | Alternative |
|---|---:|---:|---:|---:|---:|
| Original order | 41.238 | 8.331 | 3.173 | 3.225 | 3.459 |
| Shuffled | 57.340 | 22.341 | 10.384 | 9.125 | 9.683 |

The native ordering reversed again. The original-order advantage for Rust remained small and its quartiles overlapped Rattle's. Rattle finished first in 191 of 200 shuffled comparisons with Rust. The game API to Rattle median ratios were 12.79× and 6.28×. Run `python3 regen/results/check.py regen/results/replication.json` for the full tables.

The fresh workspace's checked library build took 254.54 s including dependencies. Bazel attributed 0.794 s to the regeneration contract action, 1.288 s to its normal theorem action, 2.351 s to the test configuration theorem and 3.898 s to typing. The O3 workers took 18.488 s for the original and 20.216 s for the alternative with its private library. Rust took 0.604 s. This repetition checks reproducibility on one machine. It does not address hardware, compiler-version or workload diversity.
