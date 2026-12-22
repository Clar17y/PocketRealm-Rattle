# What does a sale calculation cost?

22 December 2026 · Median per 181,926 synthetic single-item decisions

**Rust was fastest in both orders.** The alternative Rattle implementation closed part of the gap. Using the same compiler and rule, it reduced the original Rattle median by about 6% ordered and 24% shuffled in the matched variants run. The alternative skips price calculations on rejected lines and moves the half-durability comparison to an equivalent integer threshold. The experiment changes those two things together.

## Warm calculations

Times are in milliseconds with inclusive quartiles. Each panel includes the same numeric JavaScript, Rust and original verified Rattle workers. The [prices panel](prices.json) adds a Node worker that calls PocketRealm's original unit calculator from its numeric decision loop. The [variants panel](variants.json) adds the alternative verified Rattle worker. Use comparisons within a panel.

| Panel | Implementation | Original order | Shuffled |
|---|---|---:|---:|
| prices | Pinned quote on Node | 5.749 (5.650–5.959) | 6.671 (6.501–6.895) |
| prices | Numeric Node | 3.303 (3.231–3.443) | 4.062 (4.006–4.219) |
| prices | Rust | 0.980 (0.929–1.040) | 1.333 (1.304–1.399) |
| prices | Rattle | 1.105 (1.059–1.185) | 2.004 (1.948–2.114) |
| variants | Rattle alternative | 0.998 (0.955–1.048) | 1.499 (1.461–1.550) |
| variants | Numeric Node | 3.240 (3.199–3.353) | 4.022 (3.968–4.160) |
| variants | Rust | 0.915 (0.881–0.966) | 1.294 (1.265–1.331) |
| variants | Rattle | 1.061 (1.020–1.105) | 1.960 (1.928–1.996) |

All workers check the same output fields, including the first rejection reason, wide gold values and storage fit. Both Node modes use the same loader. Only the pinned-quote mode calls the real TypeScript calculator on accepted lines. Both implement the surrounding numeric guard and accounting logic locally. No timed path runs an async transaction, simulated client, inventory lookup, HTTP service or real database. The numeric JavaScript workers use Float64Array storage. Every integer output and their full sum fit exactly below 2⁵³. The native workers use u32 and u64 fields.

In the variants run the alternative beat the original Rattle worker in 100 of 128 ordered and 127 of 128 shuffled comparisons. The original Rattle implementation's mathematical postcondition covers the price even on rejected sales. Its runtime computes a quote before multiplying by zero. The alternate proves that zero proceeds require no such call.

## Process costs

The prices panel used twelve independent launches per order after one discarded launch, with a warm filesystem cache. Startup ends on the first worker message. Node starts Git subprocesses to load pinned TypeScript blobs and registers the module hooks during startup in both modes. These are reproduction costs. The fresh total includes parsing, first computation, checksumming, output formatting, a worker memory probe and shutdown. The full-file comparison follows the timer. Times are milliseconds. Peak memory is each worker's Linux `VmHWM` after output, in MiB, excluding separate child processes.

| Order | Implementation | Startup | Parse | First pass | Total | Peak |
|---|---|---:|---:|---:|---:|---:|
| ordered | Pinned quote on Node | 126.435 | 126.151 | 12.313 | 372.009 | 136.80 |
| ordered | Numeric Node | 125.529 | 123.845 | 10.169 | 362.912 | 137.12 |
| ordered | Rust | 0.937 | 22.483 | 0.843 | 60.484 | 20.43 |
| ordered | Rattle | 0.471 | 31.339 | 1.129 | 61.797 | 17.44 |
| shuffled | Pinned quote on Node | 125.357 | 126.524 | 10.364 | 362.699 | 135.79 |
| shuffled | Numeric Node | 122.593 | 129.955 | 8.466 | 372.035 | 135.56 |
| shuffled | Rust | 0.902 | 24.938 | 1.276 | 63.463 | 20.43 |
| shuffled | Rattle | 0.437 | 32.531 | 1.976 | 64.011 | 17.44 |

Rattle streams the TSV. Rust and Node read a whole input buffer. Cold phases reflect the parser and data layout as well as runtime differences. The other panel and quartiles for both panels are available from the reader.

## How to check the result

The [driver](../benchmark.py) runs a [balanced sequence](../../measure/matched.py) on logical CPU 15 of a Ryzen 7 5700X3D in Ubuntu 24.04 under WSL 2. Each panel first uses the original order, then a shuffle of intact request and response pairs with seed 20261222. Per order eight groups of four processes each discard twelve warm-ups before sixteen measured passes. Warm computation includes storing the results in reusable buffers. All 3,792 checksums across the two panels were 4,522,060,926,268,905 and all 336 full outputs matched the appropriate digest. Repeated observations within a process are correlated. The cohorts contain many deliberate rejections and boundary inputs.

The [build record](build.json) contains single-run observations extracted from GNU time, the Bazel profiles and the implementation task duration. Raw machine logs remain private. The existing compiler took 235.79 s to check the library with dependencies in a fresh Linux workspace. GNU time reported a maximum process RSS of 8,891,616 KiB. Bazel's contract action took 3.106 s and the normal theorem action 2.277 s. Test execution and preparation took 19.15 s. The original linked whole-program O3 executable took 18.92 s including its 4.963 s theorem and 5.478 s verdict actions. These action durations can overlap. The optimized Rust control took 0.566 s to build with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The Node version was 24.24.0. The experiments do not isolate the marginal cost of theorem checking.

One implementation worker wrote the library, tests and a proof lemma against the earlier contract. Its first native attempt passed. The task lasted about 18 min including an eight-minute delay in a shell check after the successful build. This was a tooling issue. No compiler restart or source correction was needed. Complete token costs and human review time are unavailable. [Scope and correctness evidence](../README.md) explain why a proved numeric result can still exceed the storage range.

Run `python3 sales/results/check.py` from the root to recompute the tables. Use `--verify-sources` to check the recorded manifests and generate a temporary copy of the alternative to verify its source hash.
