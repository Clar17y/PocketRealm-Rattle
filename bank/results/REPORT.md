# Time to project a turn-bank operation

22–23 December 2026 · One batch of 313,584 recorded calls

**Rust and Rattle had similar warm medians in input order.** Rust was faster after shuffling. The numeric Node control was faster than the Node loop using the game's original calculator. None of these timed loops connects to a database.

## Warm calculation

Milliseconds per batch, median with inclusive quartiles. The original order groups many similar calls. The second order permutes intact request and response pairs with seed 20261222 and renumbers their row IDs.

| Implementation | Original order | Shuffled |
|---|---:|---:|
| Game calculator | 19.882 (19.420–20.681) | 26.080 (25.668–26.670) |
| Numeric Node | 9.289 (9.103–9.633) | 13.423 (13.222–13.710) |
| Rust | 2.542 (2.428–2.695) | 3.538 (3.450–3.701) |
| Rattle | 2.615 (2.499–2.751) | 4.929 (4.830–5.111) |

The [game mode](../bench.mjs) uses the pinned TypeScript calculator, reusable Date objects and a numeric driver for the recorded conditional writes. The other Node mode uses direct arithmetic with the same driver. The [Rust](../bench.rs) and [Rattle](../replay/src/main.rt) workers compute the same eight outputs. The offline TypeScript service fixture runs separately from timing. Rattle finished ahead of Rust in 53 of 128 ordered comparisons and none of the 128 shuffled comparisons.

## Fresh launches

Medians in milliseconds, with whole-worker peak memory in MiB. Startup includes loading the pinned Git blobs in both Node modes. The memory probe reads the worker's own Linux `VmHWM` after flushing the output. It excludes separate Git child processes. Wall time includes setup, parsing, output initialization, computation, checksum, formatting, writing, control messages, the probe and shutdown. The digest is checked after exit.

| Order | Engine | Startup | Parse | First pass | Total | Peak |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game calculator | 126.103 | 255.560 | 66.562 | 579.875 | 187.09 |
| ordered | Numeric Node | 132.582 | 255.583 | 26.566 | 536.942 | 186.09 |
| ordered | Rust | 0.891 | 49.549 | 2.721 | 120.964 | 61.48 |
| ordered | Rattle | 0.452 | 75.642 | 2.865 | 130.753 | 48.64 |
| shuffled | Game calculator | 127.249 | 262.365 | 38.871 | 562.257 | 185.79 |
| shuffled | Numeric Node | 129.989 | 259.258 | 20.174 | 542.769 | 185.65 |
| shuffled | Rust | 0.899 | 51.707 | 3.653 | 125.286 | 61.52 |
| shuffled | Rattle | 0.433 | 76.951 | 4.868 | 135.214 | 48.64 |

The Node and Rust loops use flat 64-bit inputs and signed 32-bit outputs. Rattle uses typed records with mixed field widths and constructs the three snapshots during parsing. Parsing, buffer layout and runtime overhead affect the comparison. These are batched calculations, with no per-attempt I/O or actual conflict retries against storage. They do not estimate application speedup.

## Reproduction and effort

The [measurement](../benchmark.py) used a Ryzen 7 5700X3D, Ubuntu 24.04 on WSL 2 and Linux logical CPU 15. The pinned compiler built whole-program O3 with fallback disabled. Node was 24.24.0. Rust used rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Per order, eight groups of four processes each ran twelve discarded and sixteen measured passes in balanced order. Twelve fresh groups followed one discard. All 1,896 checksums were 4,409,211,101,647 including a one-unit offset per output field. The full results of all 168 workers matched. Measurements within a process are correlated.

The [build record](build.json) separates the initial candidate from simplification. The first library check took 240.48 s with dependencies, with 8,936,076 KiB maximum process RSS. Six tests took 19.37 s and the first O3 build took 18.46 s. The implementation worker's total elapsed time was about 10 min 53 s. The later simplification combined the two tier paths. The first edit failed at type inference for `saturating_sub` after 6.26 s. An explicit u32 pair annotation fixed that issue. The second edit passed the same contract, tests and all replays. With caches available, these build steps took 16.24 s, 18.07 s and 12.86 s. The final library theorem action took 3.358 s and the linked verdict action 5.354 s. Rust compiled in 0.549 s. These are single observations with different cache states and assurance levels. Model-token totals and human review time are unavailable.

The [reader](check.py) recomputes the [sample](timing.json) statistics, checks the order balance and reconciles the attempted writes with the call outcomes. The game harness, adapter and clock model remain outside the pure function proofs.
