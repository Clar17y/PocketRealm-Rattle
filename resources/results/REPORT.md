# Rest calculation performance

23 December 2026 · 362,994 rest calculations per batch

**Rust had the lowest warm median in both orders.** Relative to Rattle, the game calculators on Node took 3.42× as long ordered and 2.01× shuffled. Direct numeric JavaScript took 1.63× and 1.52× as long. These comparisons concern the three pure rest calculations and per-turn rates. No tax, passive regeneration, service eligibility, persistence or networking is timed in that loop.

## Warm results

Median milliseconds with inclusive quartiles. Every worker reads five 32-bit inputs and stores turns used plus binary64 credit and resulting resource amount. The [game worker](../bench.mjs) calls the original rate and rest functions. Its other mode uses direct arithmetic. [Rust](../bench.rs) and [Rattle](../replay/src/main.rt) use the same domain and operation order.

| Worker | Original | Shuffled |
|---|---:|---:|
| Game calculators | 4.771 (4.626–5.081) | 6.860 (6.696–7.121) |
| Numeric Node | 2.272 (2.196–2.405) | 5.162 (5.095–5.380) |
| Rust | 1.301 (1.271–1.375) | 2.983 (2.948–3.091) |
| Rattle | 1.395 (1.362–1.458) | 3.405 (3.376–3.525) |

Rattle finished ahead of Rust in 21 of 128 ordered comparisons and 4 of 128 shuffled comparisons. It finished ahead of both Node modes on every matched warm pass. The different runtimes and compilers preclude attribution of a runtime difference to proof checking.

## Fresh launches

Medians of twelve launches per input order with a warm filesystem cache. Times are in ms. Both Node modes read pinned source blobs through Git during startup and load the same TypeScript modules. The native builds were already complete. Total time includes startup, validation, output setup, one compute pass, checksum, output, memory probe and shutdown. Full-file checking comes afterward. Peak MiB measures the worker's own Linux `VmHWM`, after output and before shutdown. Separate Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game calculators | 143.463 | 46.174 | 24.067 | 339.121 | 131.18 |
| ordered | Numeric Node | 146.206 | 47.503 | 14.049 | 343.756 | 131.30 |
| ordered | Rust | 0.923 | 19.663 | 1.291 | 68.501 | 17.52 |
| ordered | Rattle | 0.470 | 31.061 | 1.405 | 73.371 | 15.89 |
| shuffled | Game calculators | 145.389 | 49.859 | 11.096 | 347.484 | 131.71 |
| shuffled | Numeric Node | 146.153 | 47.307 | 10.501 | 340.350 | 131.32 |
| shuffled | Rust | 0.895 | 20.676 | 3.002 | 71.827 | 17.49 |
| shuffled | Rattle | 0.461 | 31.590 | 3.432 | 77.354 | 15.89 |

Node and Rust parse whole-file buffers while Rattle streams the input. These differences and output formatting contribute to fresh measurements. The numbers cannot forecast an improvement in player-visible latency.

## Protocol and costs

The [driver](../benchmark.py) uses the [shared measurement code](../../measure/matched.py). All four engines alternate on one Linux CPU (15) under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Eight groups per order use twelve discarded and sixteen measured passes. Each order includes a discarded fresh group before the twelve recorded launches. The shuffled order permutes intact input/answer pairs with seed 20261222. These within-process measurements are correlated.

The worker checksums include the turns used and the XOR of the two unsigned 32-bit halves of each floating result. All 1,896 passes matched 912,243,599,654,445. All 168 workers also produced the complete expected file, including all bits of each floating result. Run `python3 resources/results/check.py` for the [raw measurements](timing.json) and table checks.

The [build record](build.json) covers one run with a prebuilt compiler. The first checked library build took 241.74 s including dependencies with a maximum process RSS of 9,071,160 KiB. Tests took 19.31 s. The implementation agent completed its candidate in about 9 min 17 s including verification. There was no kernel proof repair. An adapter check failed after 6.49 s because a multiline ghost annotation started on the opening-brace line. Moving the annotation below the brace produced a verified O3 executable in 18.96 s. After simplifying the stamina average and recovery logic, the final link and any required rechecking took 21.89 s. Bazel attributed 3.424 s to the final library theorem action and 5.072 s to the verdict. The conventional Rust control took 0.557 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Different build scopes and caches limit cost comparisons. Full development token counts and human review time were not measured.
