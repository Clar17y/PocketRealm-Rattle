# Cost of a checked raid transition

22 December 2026 · Ryzen 7 5700X3D · Ubuntu 24.04 under WSL 2

**Rust was fastest in the warm numeric comparison.** Rattle took about 17% longer in input order and 15% longer after shuffling. Both native implementations were faster than direct numeric JavaScript on Node. The [correctness result](../README.md) is separate. One arithmetic rewrite changes who wins in some synthetic cases.

## Warm loops

Values are median milliseconds per 100,000 rounds with inclusive quartiles in parentheses. All three numeric workers read sixteen interleaved u32 inputs and store fifteen u32 fields. The measured loop includes the damage calculation, branch-dependent trace and state transition. It excludes command traffic, parsing, checksum and file output.

| Numeric implementation | Original sample order | Shuffled | Million rounds/s, ordered | Million rounds/s, shuffled |
|---|---:|---:|---:|---:|
| [JavaScript on Node](../bench.mjs) | 3.844 (3.708–3.996) | 4.086 (3.938–4.255) | 26.01 | 24.48 |
| [Rust](../bench.rs) | 1.502 (1.450–1.567) | 1.592 (1.544–1.714) | 66.59 | 62.83 |
| [Rattle O3](../replay/src/main.rt) | 1.759 (1.701–1.842) | 1.835 (1.776–1.954) | 56.85 | 54.51 |

Numeric Node took 2.19× and 2.23× the original and shuffled Rattle times respectively. Rattle finished ahead of numeric Node in 256 of 256 matched observations and ahead of Rust in 20 of 256. Per-group Rust/Rattle median ratios ranged from 0.835 to 0.873 ordered and 0.846 to 0.929 shuffled. A single host and two compilers cannot establish a general language ranking or a cost attributable specifically to verification.

### Full resolver context

The [game mode](../game.mjs) ran the real bundled TypeScript resolver on the same 100,000 inputs. It took **245.021 ms** (235.002–256.003) in input order and **250.108 ms** (242.900–261.923) shuffled. That work includes fixture construction, object allocation, template and target handling, actual RNG callbacks, state copies, complete logging and projection onto the numeric output. Most of this work is absent from the numeric kernels. Dividing those timings by the Rattle time would conflate workload and implementation. None of these measurements represents an HTTP endpoint.

## Fresh processes

Medians of twelve fresh launches per order with warm filesystem caches. Times are in ms, memory in MiB. Node loads the same game bundle in both modes. Total time includes startup, reading and validating the TSV, output setup, one compute pass, checksum, file formatting, writing, memory probing and exit. The full-file comparison follows the timer. Phase medians are not additive.

| Order | Worker | Startup | Parse | First compute | Total | Peak |
|---|---|---:|---:|---:|---:|---:|
| Original | Numeric Node | 37.234 | 35.330 | 16.777 | 197.920 | 94.63 |
| Original | Rust | 0.926 | 16.346 | 1.458 | 60.804 | 14.28 |
| Original | Rattle | 0.474 | 24.003 | 1.787 | 56.302 | 12.15 |
| Shuffled | Numeric Node | 35.098 | 35.222 | 14.023 | 188.335 | 94.93 |
| Shuffled | Rust | 0.945 | 16.950 | 1.597 | 62.124 | 14.24 |
| Shuffled | Rattle | 0.479 | 24.235 | 1.839 | 56.162 | 12.15 |

Fresh full-resolver totals were 1,143.479 ms ordered and 1,108.353 ms shuffled. Peaks were 116.71 and 116.34 MiB. The harness reads each live worker's Linux `VmHWM` after output and before exit. Different input buffers, parser and output implementations affect both total time and memory. Rattle streams the TSV while Rust and Node read the whole file.

## How to audit the comparison

The [driver](../measure.py) uses Python's seed 20261222 to sample 100,000 distinct requests without replacement from a million. It restores the selected input order, then separately shuffles intact input/answer pairs with the same seed and renumbers row IDs. The two orders use the same requests. They are not independent samples from live gameplay.

Workers run sequentially on logical CPU 15. Each order has eight groups of four processes, each with eight warm-ups and sixteen measured passes. Four balanced sequences rotate both position and immediate neighbours. Twelve fresh groups follow one discarded group. Across both orders all 1,640 passes matched the expected sum of 48,942,277,825, including warm-ups and discarded launches. All 168 workers also wrote the complete expected file. The data are correlated within a process. We report distributions across passes and variation between groups.

Run `python3 raid/results/check.py` to validate [the samples](samples.json) and print both orders. The reader checks the source file set, digest formats, sample size, timing consistency, ordering and grid hashes. Add `--verify-sources` to compare current files with the recorded source digests. Full output validation occurs in the Linux measurement run.

## Proof and development effort

A fresh Bazel workspace with the existing pinned compiler took 301.41 s to check the library and dependencies. The maximum process RSS reported by GNU time was 9,083,988 KiB. The library profile attributed 3.478 s to contracts, 2.693 s to the normal theorem, 4.643 s to the test theorem and 1.119 s to typing for this crate. These actions can overlap. The boundary tests took another 20.85 s. The first linked O3 replay and timing executable took 19.91 s including a 5.553 s theorem action and a 5.519 s verdict action. The timing run reused that verified executable. The Rust benchmark worker compiled in 0.548 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The two build workloads differ.

Rattle ran with its pinned default x86-64 Linux target. Its [machine model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md#the-machine) assumes an x86-64-v3 processor. The two builds did not establish identical instruction selection or optimization passes.

The implementation task for the checked library and tests took about 10 min 16 s including its initial build. The author used the frozen specification, without the expected files. The first native attempt passed. The reference generator, wrapper, benchmark controls and analysis took additional work. We lack complete session token accounting and human review minutes. We have not measured maintenance costs across changing contracts.

**Migration implication.** Keep the checked arithmetic and transition as a bounded candidate. A production replacement would also have to reproduce action and target selection, effect lifecycles, logs and integration behavior. The benchmark alone does not justify moving these calls across a process boundary.
