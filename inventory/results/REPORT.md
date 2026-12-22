# Fast in a loop, expensive across a pipe

22 December 2026 · AMD Ryzen 7 5700X3D · Ubuntu 24.04 on WSL 2

An early exit made the verified Rattle calculation faster in both orders. Its warm median was below Rust's in the original order and above Rust's after shuffling. **Calling the Rattle process once per plan cost about 23–24 microseconds in two runs.** Local numeric JavaScript cost 29–31 nanoseconds per plan in the same small transport experiment. Batching reduced the difference but did not close it.

## In-process numeric work

Medians and inclusive quartiles in ms per 356,294 requests. The [numeric Node](../bench.mjs) and [Rust](../bench.rs) controls both stop once demand is satisfied. The original Rattle loop traverses every element and guards the work after the request is filled. Its [alternative](../variants.py) exits early with the same invariant. The two native languages use pointer-sized delete counts. Node uses u32 counts, sufficient for this grid.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Numeric Node | 9.352 (8.659–9.916) | 12.609 (12.321–13.028) |
| Rust | 2.976 (2.886–3.196) | 4.791 (4.660–5.065) |
| Rattle full scan | 4.040 (3.910–4.251) | 7.967 (7.832–8.258) |
| Rattle early exit | 2.466 (2.351–2.632) | 5.488 (5.351–5.630) |

The full scan to early-exit median ratios were 1.64× and 1.45×. The early-exit version took less time than Rust in 118 of 128 ordered comparisons and six of 128 shuffled comparisons. Rust and Rattle both benefited from native execution on this grid. These measurements do not establish an inherent performance advantage for verification.

Every pass reads the same variable-length inputs and stores all six numeric outputs. The grid has 3,940,590 stack entries across 356,294 requests. It includes many short sequences and cases near exact boundaries. Input and result storage differ between runtimes. We did not time the real service or its synthetic database client in the numeric comparison. That would add asynchronous calls, data selection, object allocation and exceptional control flow.

## Fresh launches

Medians for twelve fresh processes per engine and order, warm filesystem cache. Startup ends at the first worker message. Parsing includes input validation. Total includes output initialization, one pass, checksum, output formatting and file writes, process control, the memory probe and exit. The digest check follows the timer. The process high-water mark comes from the live worker's Linux `VmHWM` after output and before quitting.

| Order | Engine | Startup ms | Parse ms | First pass ms | Total ms | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| Original | Node | 27.675 | 250.129 | 59.725 | 582.736 | 319.76 |
| Original | Rust | 0.938 | 115.690 | 3.240 | 191.061 | 50.68 |
| Original | Full scan | 0.468 | 80.020 | 4.083 | 129.816 | 49.91 |
| Original | Early exit | 0.469 | 77.992 | 2.615 | 129.878 | 49.91 |
| Shuffled | Node | 26.686 | 248.945 | 19.297 | 575.123 | 321.74 |
| Shuffled | Rust | 0.891 | 116.379 | 4.742 | 193.573 | 50.67 |
| Shuffled | Full scan | 0.448 | 82.621 | 7.936 | 137.557 | 46.07 |
| Shuffled | Early exit | 0.435 | 84.547 | 5.456 | 135.288 | 46.08 |

Node holds a separate typed array per case and reads the input file into memory. The native workers stream the input and retain vectors. Peak memory describes the whole worker. The observed peak does not isolate the space needed by the algorithm.

## Crossing the process boundary

The [transport probe](../transport.mjs) uses 8,192 evenly spaced requests from the original order. Timing includes converting the inputs to TSV in Node, writing a batch to a long-lived early-exit Rattle worker, computing, receiving the response, checking its framing and converting all outputs back into numbers. There is one outstanding batch. The local control uses the same already-parsed requests and output buffer. Exact equality of every field is checked after the timer. Each run balances positions and immediate neighbours across six modes, using six warm-ups and 18 measured passes per mode. Each file records CPU, Node version and hashes of the worker, Node executable, scripts and inputs. Both processes share one logical CPU.

| Plans per exchange | [First trial](transport-first.json), ns/plan | [Repeat](transport.json), ns/plan |
|---|---:|---:|
| Local JavaScript, no pipe | 28.90 | 30.97 |
| 1 | 22,655.08 | 24,010.45 |
| 8 | 4,166.67 | 4,388.61 |
| 64 | 1,744.90 | 1,815.42 |
| 512 | 1,329.55 | 1,317.53 |
| 4,096 | 1,318.94 | 1,297.86 |

For this operation, a long-lived TSV worker is a poor boundary for an individual request. The experiment includes serialization and scheduling. It does not measure binary protocols, parallel clients, shared memory, native bindings or real database latency. The boundary might be useful for a much larger unit of work. That needs a separate measurement.

## Protocol and engineering cost

The [driver](../benchmark.py) used CPU 15 with Node 24.24.0, rustc 1.99.0-nightly (`d453bdd8f`, edition 2021, O3, x86-64-v3) and verified Rattle whole-program O3 with fallback disabled. In each order the [schedule](../../measure/matched.py) balances positions and immediate neighbours. Eight process groups per order each discarded twelve warm-ups before sixteen measured passes. The second order shuffles intact input and output pairs with seed 20261222. Fresh launches follow one discarded group. All 1,896 passes had checksum 372,491,661,483,068. All 168 full files matched. Passes within a worker are correlated.

The original checked library build took 272.05 s including dependencies, with 8,926,552 KiB maximum process RSS. The first test run took 20.54 s. After simplifying the result assembly and using saturating slot subtraction, building and checking both linked executables together took 22.99 s with dependencies cached. The normal library theorem actions took 4.046 s for the full scan and 3.789 s for early exit. These actions can overlap and include tool overhead. The Rust benchmark worker compiled in 0.263 s. Different cache and assurance levels preclude a direct build-speed claim.

The implementation worker had the frozen contract, the specification and a suggested loop invariant. Its first checked candidate passed. The task took about 9 min 15 s including the build. The primary supplied the alternate algorithm and integrated the service fixture and measurements. These times exclude earlier research and subsequent review. Complete token counts and human review times were not recorded. The cost and safety of production integration remain unmeasured.

The table uses a complete rerun after adding independent source and executable metadata to each transport trial. An earlier pilot with the same worker hashes gave early-exit medians of 2.402 and 5.314 ms, and one-at-a-time transport medians of 23.28 and 23.94 microseconds per plan. Those pilot observations are excluded from the tables. The ranking by input order was the same.

Run `python3 inventory/results/check.py` to check sample completeness and reproduce the [recorded comparison](timing.json). Use `--verify-sources` at the measured revision to also check the source manifest. [Reproduction instructions](../README.md#reproduce) include the native checks.
